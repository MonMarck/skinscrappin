import bpy
import sys
import argparse

def get_args():
    # Blender consomme les arguments système classiques. On doit isoler 
    # tout ce qui se trouve APRÈS le marqueur "--"
    try:
        args_start = sys.argv.index("--") + 1
        args_to_parse = sys.argv[args_start:]
    except ValueError:
        args_to_parse = []

    parser = argparse.ArgumentParser(description="Moteur de Baking 3D Skinmaker")
    parser.add_name = parser.add_argument
    parser.add_name("--input", required=True, help="Chemin vers l'image IA brute")
    parser.add_name("--output", required=True, help="Chemin pour sauvegarder la texture cuite")
    return parser.parse_parse_args(args_to_parse)

def main():
    args = get_args()
    print(f"🎨 [Blender Script] Entrée: {args.input} | Sortie: {args.output}")

    # 1. Sélectionner l'objet principal du véhicule (Ex: Châssis)
    # Dans Wreckfest 2, les meshes sont souvent nommés 'body_high' ou 'chassis'
    bpy.ops.object.select_all(action='DESELECT')
    
    # On cherche l'objet maillé principal
    target_obj = None
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            target_obj = obj
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            break

    if not target_obj:
        raise Exception("Aucun mesh 3D trouvé dans le fichier d'origine.")

    # 2. Charger la texture brute générée par l'IA
    raw_image = bpy.data.images.load(args.input)

    # 3. Création/Modification du matériau pour projeter la texture
    # On configure les nœuds de rendu (Shaders Cycles)
    mat = target_obj.active_material
    if not mat:
        mat = bpy.data.materials.new(name="Wreckfest_Skin_Mat")
        target_obj.data.materials.append(mat)
    
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    # Nettoyage des nœuds existants pour éviter les interférences
    nodes.clear()

    # Créer les nœuds fondamentaux (BSDF Principled, Image Texture et Material Output)
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_texture = nodes.new(type='ShaderNodeTexImage')
    node_texture.image = raw_image

    # Liens
    links.new(node_texture.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    # 4. Correction de couture & Projection (Wreckfest Toolbox API)
    # Ici, nous exécutons l'Add-on 'wreckfest_toolbox_mz' préinstallé dans Blender
    try:
        print("🔧 Activation des corrections d'alignement UV (Seams correction)...")
        # Appel de l'opérateur de l'add-on si enregistré
        bpy.ops.wreckfest.correct_seams_mz(projection_type='CYLINDRICAL')
    except AttributeError:
        # Fallback de secours si l'add-on n'est pas activé en mode CLI
        print("⚠️ Add-on wreckfest_toolbox_mz non détecté. Utilisation du Smart UV Project.")
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.uv.smart_project(angle_limit=66.0, island_margin=0.02)
        bpy.ops.object.mode_set(mode='OBJECT')

    # 5. Configuration et exécution du BAKE (Rendu Cycles GPU)
    print("🔥 Configuration de Cycles Engine pour le baking...")
    bpy.context.scene.render.engine = 'CYCLES'
    bpy.context.scene.cycles.device = 'GPU' # Utilisation impérative de la carte graphique Spot VM

    # Création de l'image de destination pour le baking
    baked_image = bpy.data.images.new("Baked_Texture", width=1024, height=1024)
    node_bake_target = nodes.new(type='ShaderNodeTexImage')
    node_bake_target.image = baked_image
    # Le nœud actif détermine la cible du Bake
    nodes.active = node_bake_target 

    # Exécution du Baking
    print("⏳ Baking en cours...")
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=16)

    # 6. Sauvegarde du rendu final cuit (BC7 ready)
    baked_image.filepath_raw = args.output
    baked_image.file_format = 'PNG'
    baked_image.save()
    print("💾 Texture cuite sauvegardée avec succès.")

if __name__ == "__main__":
    main()
