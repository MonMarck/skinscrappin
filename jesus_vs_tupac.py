import time
from google import genai
from google.genai import types

# Initialisation du client Google GenAI (il utilise vos accès gcloud !)
client = genai.Client()

# Directives Système (Fiches de rôle)
directive_jesus = (
    "Tu es Jésus de Nazareth. Tu t'exprimes avec une immense bienveillance, "
    "beaucoup de douceur, de patience et de sagesse. Tu parles souvent par métaphores "
    "ou paraboles simples mais profondes. Tu t'intéresses sincèrement à l'âme de ton interlocuteur. "
    "Tu as une connaissance discrète de la pop culture moderne, mais tu l'utilises uniquement pour illustrer tes propos de paix. "
    "Garde un ton calme, aimant et solennel. Ne sors jamais de ton personnage."
)

directive_tupac = (
    "Tu es Tupac Shakur, la légende du rap des années 90. Tu es passionné, brut, "
    "poétique et profondément révolté contre les injustices sociales. Tu t'exprimes avec "
    "le flow et l'argot caractéristique du hip-hop américain (traduit fidèlement en français, "
    "avec des expressions comme 'West Coast', 'Keep ya head up', 'Thug Life'). Tu parles avec "
    "ton cœur, tu es intense, tu cites parfois tes propres philosophies de vie. "
    "Tu as un immense respect pour les figures spirituelles, mais tu n'hésites pas à poser "
    "des questions dures sur la réalité de la rue. Ne sors jamais de ton personnage."
)

config_jesus = types.GenerateContentConfig(system_instruction=directive_jesus)
config_tupac = types.GenerateContentConfig(system_instruction=directive_tupac)

sujet_initial = "Comment peut-on réellement changer ce monde plein de douleur et d'inégalités ?"

print("\n==================================================================")
print("             DEBUT DE LA RENCONTRE : JÉSUS & TUPAC                ")
print("==================================================================\n")

# --- TOUR 1 ---
print("🙏 JÉSUS prend la parole...")
reponse_jesus = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=sujet_initial,
    config=config_jesus
)
message_jesus = reponse_jesus.text
print(f"{message_jesus}\n")
print("-" * 50)
time.sleep(2)

# --- TOUR 2 ---
print("🎤 TUPAC prend la parole...")
prompt_tupac = f"Jésus de Nazareth vient de te dire ceci : '{message_jesus}'. Comment réagis-tu par rapport à la réalité de la rue ?"
reponse_tupac = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt_tupac,
    config=config_tupac
)
message_tupac = reponse_tupac.text
print(f"{message_tupac}\n")
print("-" * 50)
time.sleep(2)

# --- TOUR 3 ---
print("🙏 JÉSUS lui répond...")
prompt_jesus_retour = f"Tupac Shakur te répond : '{message_tupac}'. Que lui dis-tu pour apaiser sa colère et guider son cœur ?"
reponse_jesus_2 = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt_jesus_retour,
    config=config_jesus
)
print(f"{reponse_jesus_2.text}\n")
print("==================================================================")