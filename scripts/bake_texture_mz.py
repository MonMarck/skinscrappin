import bpy
import sys
import argparse
import os

# ==============================================================================
# 1. PARSING DES ARGUMENTS (Depuis l'Agent Ingénieur)
# ==============================================================================
# On ignore les arguments de base de Blender et on récupère ceux après '--'
argv = sys.argv
if "--" not in argv:
    argv = []
else:
    argv = argv[argv.index("--") + 1:]

parser = argparse.ArgumentParser(description="Skinmaker 3D Retro-Projection & Baking")
parser.add_argument("--input", required=True, help="Chemin local vers l'image générée par l'IA (GLIGEN)")
parser.add_argument("--output", required=True, help="Chemin de sauvegarde pour l'image finale cuite (.png)")
args = parser.parse_args(argv)

input_image_path = args.input
output_image_path = args.output

print("🪄 [MÉCANO CLOUD] Initialisation du moteur Blender (Headless)...")
print(f"📥 Source IA : {input_image_path}")
print(f"📤 Cible Bake : {output_image_path}")

# ==============================================================================
# 2. CONFIGURATION DU MOTEUR DE RENDU (CYCLES GPU)
# ==============================================================================
# Le baking natif nécessite Cycles. On force l'utilisation du GPU Cloud (CUDA)
bpy.context.scene.render.engine = 'CYCLES'
bpy.context.scene.cycles.device = 'GPU'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'CUDA'

for device in prefs.devices:
    if device.type == 'CUDA':
        device.use = True

# ==============================================================================
# 3. CHARGEMENT DES DONNÉES ET CIBLAGE DU MAILLAGE
# ==============================================================================
try:
    ai_img = bpy.data.images.load(input_image_path)
except Exception as e:
    print(f"❌ [ERREUR] Impossible de lire l'image GLIGEN : {e}")
    sys.exit(1)

# On cherche la carrosserie principale dans le template Wreckfest
# Avec wreckfest_toolbox_mz, les maillages sont souvent nommés 'Body' ou 'Chassis'
car_object = None
for obj in bpy.context.scene.objects:
    if obj.type == 'MESH' and ('body' in obj.name.lower() or 'chassis' in obj.name.lower()):
        car_object = obj
        break

if not car_object:
    print("❌ [ERREUR] Impossible de trouver le maillage de la carrosserie dans le fichier .blend.")
    sys.exit(1)

# Sélectionner l'objet actif pour le baking
bpy.context.view_layer.objects.active = car_object
car_object.select_set(True)

# ==============================================================================
# 4. MANIPULATION DU SHADER NODE TREE (Injection de la texture)
# ==============================================================================
material = car_object.active_material
if material and material.use_nodes:
    nodes = material.node_tree.nodes
    links = material.node_tree.links

    # Nettoyage des anciens nœuds d'image résiduels
    for node in nodes:
        if node.type == 'TEX_IMAGE':
            nodes.remove(node)

    # Nœud 1 : L'image source (La texture IA plate)
    source_node = nodes.new(type='ShaderNodeTexImage')
    source_node.image = ai_img
    source_node.name = "AI_Source_Decals"
    
    # On connecte l'image source au canal de couleur de base (Albedo)
    # L'add-on wreckfest_toolbox_mz génère des groupes de nœuds spécifiques, 
    # mais en phase de bake, on s'assure qu'elle frappe le Principled BSDF
    principled = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if principled:
        links.new(source_node.outputs['Color'], principled.inputs['Base Color'])

    # Nœud 2 : L'image cible (Le résultat du Bake)
    # Résolution haute (ex: 2048x2048) avec support Alpha (RGBA) pour le système CRAP-IT
    baked_img = bpy.data.images.new("Skinmaker_Baked_Output", width=2048, height=2048, alpha=True)
    bake_node = nodes.new(type='ShaderNodeTexImage')
    bake_node.image = baked_img
    bake_node.name = "Bake_Target"

    # CRITIQUE : Le nœud cible doit être sélectionné ET actif pour que Blender bake dessus
    bake_node.select = True
    nodes.active = bake_node

# ==============================================================================
# 5. CUISSON (BAKING) ET CORRECTION DES COUTURES (SEAMS)
# ==============================================================================
print("🔥 [MÉCANO CLOUD] Rétroprojection et cuisson UV en cours...")

# On bake UNIQUEMENT la couleur pure (Albedo) sans intégrer les ombres du modèle 3D
# Cela garantit nos couleurs pures (#ff0000, etc.) pour le masquage dynamique en jeu
bpy.ops.object.bake(
    type='DIFFUSE',
    pass_filter={'COLOR'},
    use_clear=True,
    margin=16,          # LA MAGIE : Fait baver la texture de 16 pixels hors des îles UV pour tuer les seams !
    margin_type='EXTEND'
)

# ==============================================================================
# 6. SAUVEGARDE ET NETTOYAGE
# ==============================================================================
baked_img.filepath_raw = output_image_path
baked_img.file_format = 'PNG'
baked_img.save()

print(f"✅ [MÉCANO CLOUD] Succès ! Texture .png finalisée et exportée vers : {output_image_path}")
