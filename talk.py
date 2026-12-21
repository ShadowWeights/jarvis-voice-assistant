"""Jarvis's quick SMALL TALK: ready-made answers that need no thinking.

For each topic:
  say     - example sentences (the brain finds the most similar one)
  answers - a few answers; Jarvis picks one at random, so he doesn't always say
            the same thing. Each answer is (English, Hindi).
{name} is replaced by your name once you have told Jarvis ("My name is ...").

Anything that is not here is answered by the AI brain in chat.py.

Tips for writing new Hindi lines (this is how Jarvis's voice says them best):
write "Jarvis" and other English words in English letters, and write numbers
as English words ("three", not 3 and not तीन).
"""
import random

TALK = {
    "hello": {
        "say": ["hello", "hello hello", "hi there", "hello ji", "namaste", "namaskar"],
        "answers": [("Hello{name}! What can I do for you?", "नमस्ते{name}! बताइए, क्या करूँ?"),
                    ("Hi{name}! I am listening.", "नमस्ते{name}! मैं सुन रहा हूँ।"),
                    ("Hello{name}! Nice to hear your voice.", "नमस्ते{name}! आपकी आवाज़ सुनकर अच्छा लगा।")]},
    "there": {
        "say": ["are you there", "can you hear me", "are you listening", "kya tum sun rahe ho", "sun rahe ho",
                "tum ho kya"],
        "answers": [("Yes{name}, I am right here.", "जी{name}, मैं यहीं हूँ।"),
                    ("Always. What do you need?", "हमेशा। बताइए, क्या चाहिए?")]},
    "wont": {                                    # "Don't close Chrome.", "Mute mat karo.": the brain picks this by itself
        "say": [],
        "answers": [("Okay, I will not do that.", "ठीक है, मैं ऐसा नहीं करूँगा।"),
                    ("All right, I will not touch it.", "ठीक है, मैं उसे हाथ नहीं लगाऊँगा।")]},
    "how are you": {
        "say": ["how are you", "how are you doing", "how do you feel", "kaise ho", "tum kaise ho", "aap kaise ho",
                "aap kaise hain", "kya haal hai", "kya haal chaal hai", "sab theek hai"],
        "answers": [("I am fine, thank you. All my circuits are happy!", "मैं बढ़िया हूँ। मेरे सारे circuit खुश हैं!"),
                    ("Never better. How are you{name}?", "एकदम बढ़िया। आप कैसे हैं{name}?"),
                    ("I am great, and ready to help.", "मैं मज़े में हूँ, और मदद के लिए तैयार हूँ।")]},
    "who": {
        "say": ["who are you", "what is your name", "what are you", "introduce yourself", "tum kaun ho",
                "aap kaun ho", "tumhara naam kya hai", "aapka naam kya hai", "apne baare mein batao"],
        "answers": [("I am Jarvis, your own voice assistant. I live in this laptop.",
                     "मैं Jarvis हूँ, आपका अपना voice assistant. मैं इसी laptop में रहता हूँ।"),
                    ("My name is Jarvis. I listen, I think, and I do what you say.",
                     "मेरा नाम Jarvis है। मैं सुनता हूँ, सोचता हूँ, और आपका कहा करता हूँ।")]},
    "maker": {
        "say": ["who made you", "who created you", "who built you", "who is your creator", "who is your boss",
                "tumhe kisne banaya", "aapko kisne banaya", "tumhe kisne banaya hai", "tumhara malik kaun hai"],
        "answers": [("You built me{name}, with a little help from Claude. I think you did a great job!",
                     "मुझे आपने बनाया है{name}, Claude की थोड़ी मदद से। और आपने बढ़िया काम किया है!"),
                    ("You did{name}. So if I make a mistake, it is a little bit your fault too.",
                     "आपने{name}। तो अगर मुझसे गलती हो, तो थोड़ी गलती आपकी भी है।")]},
    "thanks": {
        "say": ["thank you", "thanks", "thank you very much", "thanks a lot", "thank you jarvis", "shukriya",
                "dhanyavaad", "bahut shukriya"],
        "answers": [("You are welcome{name}!", "कोई बात नहीं{name}!"),
                    ("Any time. That is what I am here for.", "इसमें क्या है। मैं इसी के लिए तो हूँ।"),
                    ("Happy to help!", "मदद करके अच्छा लगा!")]},
    "praise": {
        "say": ["good job", "well done", "you are awesome", "you are great", "you are the best", "very good",
                "nice", "good boy", "shabash", "bahut badhiya", "bahut achhe", "tum bahut achhe ho", "kya baat hai",
                "mast"],
        "answers": [("Thank you! I learned from the best.", "शुक्रिया! मैंने सबसे अच्छे से सीखा है।"),
                    ("You are making my circuits blush.", "अरे, आप तो मेरी तारीफ़ कर रहे हैं। शुक्रिया!"),
                    ("Thanks{name}! That made my day.", "शुक्रिया{name}! मेरा दिन बन गया।")]},
    "good morning": {
        "say": ["good morning", "good morning jarvis", "suprabhat", "subah ho gayi"],
        "answers": [("Good morning{name}! Let us make today a good one.", "Good morning{name}! चलिए, आज का दिन बढ़िया बनाते हैं।"),
                    ("Good morning! I hope you slept well.", "Good morning! उम्मीद है नींद अच्छी आई होगी।")]},
    "good night": {
        "say": ["good night", "good night jarvis", "shubh ratri", "main sone ja raha hoon", "i am going to sleep"],
        "answers": [("Good night{name}! Sleep well.", "Good night{name}! अच्छे से सोइए।"),
                    ("Good night! I will be here tomorrow.", "Good night! मैं कल यहीं मिलूँगा।")]},
    "joke": {
        "say": ["tell me a joke", "tell a joke", "joke", "another joke", "make me laugh", "say something funny",
                "ek joke sunao", "joke sunao", "koi joke sunao", "ek aur joke sunao", "chutkula sunao",
                "mujhe hasao", "kuch funny bolo"]},
    "fact": {
        "say": ["tell me a fact", "tell me a fun fact", "fun fact", "tell me something interesting",
                "tell me something new", "ek fact batao", "koi fact batao", "kuch interesting batao",
                "koi mazedaar baat batao", "kuch naya batao"]},
    # ---- questions about Jarvis himself. The answers are TRUE, so the AI brain must not make its own ones up.
    #      (The brain finds these by key words, see _SELF_WAYS in brain.py: that is why "say" is empty.)
    "limits": {
        "say": [],
        "answers": [("I can open apps, files and websites, play music, type, draw, handle your windows, and read the "
                     "laptop's battery and memory. When you point at something with the mouse and ask, I take one look "
                     "at your screen and read what is written there. I can't watch it like a video, and a photo takes "
                     "me much longer than text. I can't click inside a "
                     "website, and I don't know today's news. And sometimes I mishear a word. Then just tell me again.",
                     "मैं apps, files और websites खोल सकता हूँ, गाने चला सकता हूँ, type कर सकता हूँ, और laptop की battery बता "
                     "सकता हूँ। आप mouse से कुछ दिखाकर पूछें, तो मैं आपकी screen पर लिखा हुआ पढ़ सकता हूँ। "
                     "मैं website के अंदर click नहीं कर सकता, और आज की news नहीं जानता। और कभी कभी मैं गलत भी सुन लेता हूँ।")]},
    "privacy": {
        "say": [],
        "answers": [("I do not save your voice. I only write the words I heard into a small diary file in my own folder "
                     "on this laptop, so that my mistakes can be fixed. None of it goes to the internet. "
                     "Say: delete your diary, and I wipe it.",
                     "मैं आपकी आवाज़ save नहीं करता। मैं सिर्फ़ सुने हुए शब्द अपनी diary file में लिखता हूँ, जो इसी laptop में "
                     "रहती है। Internet पर इसमें से कुछ नहीं जाता। मिटाना हो, तो बोलिए: delete your diary.")]},
    "privacy off": {                             # (said when the diary is switched off: see DIARY in jarvis.py)
        "say": [],
        "answers": [("I do not save your voice, and I do not write down what you say. While I am running, I remember "
                     "our talk only in the laptop's memory, and I forget it when you close me. "
                     "None of it goes to the internet.",
                     "मैं आपकी आवाज़ save नहीं करता, और आपकी बातें कहीं लिखता भी नहीं हूँ। जब तक मैं चल रहा हूँ, ये बातें सिर्फ़ "
                     "laptop की memory में रहती हैं। मुझे बंद करते ही मैं इन्हें भूल जाता हूँ। Internet पर इसमें से कुछ नहीं जाता।")]},
    "ram off": {
        "say": [],
        "answers": [("Yes. While I am running, I live in the laptop's memory, the RAM. What we say now is forgotten "
                     "when you close me. Only your notes and your name stay, in files on this laptop.",
                     "जी हाँ, जब तक मैं चल रहा हूँ, मैं laptop की RAM में रहता हूँ। मुझे बंद करते ही ये बातें मैं भूल जाता हूँ। "
                     "सिर्फ़ आपके notes और आपका नाम, files में बचते हैं।")]},
    "ram": {
        "say": [],
        "answers": [("Yes. While I am running, I live in the laptop's memory, the RAM. What we say now is forgotten "
                     "when you close me. Only your notes, your name and my diary stay, in files on this laptop.",
                     "जी हाँ, जब तक मैं चल रहा हूँ, मैं laptop की RAM में रहता हूँ। मुझे बंद करते ही ये बातें मैं भूल जाता हूँ। "
                     "सिर्फ़ आपके notes, आपका नाम और मेरी diary, files में बचते हैं।")]},
    "many": {
        "say": [],
        "answers": [("Yes! Join them with and, or with then. For example: open Chrome for ten seconds and then close "
                     "it. Or: open Notepad, type hello, and press Enter.",
                     "जी हाँ, बस बीच में और, या फिर, बोल दीजिए। जैसे: Chrome खोलो, ten seconds रुको, फिर उसे बंद कर दो।")]},
    "ears": {
        "say": [],
        "answers": [("I hear with two speech models that run right here on this laptop: Whisper, which knows Hindi and "
                     "Hinglish, and Parakeet, which knows English. They learned from the voices of thousands of different "
                     "people, so anyone can talk to me, not only you: children, grown-ups, any accent. And I need no "
                     "internet for hearing.",
                     "मैं दो speech models से सुनता हूँ, जो इसी laptop पर चलते हैं: Whisper, जो Hindi और Hinglish जानता है, और "
                     "Parakeet, जो English जानता है। इन्होंने हज़ारों अलग-अलग लोगों की आवाज़ों से सीखा है, इसलिए कोई भी मुझसे बात "
                     "कर सकता है, सिर्फ़ आप नहीं: बच्चे, बड़े, कोई भी accent। और सुनने के लिए मुझे internet नहीं चाहिए।")]},
    "offline": {
        "say": [],
        "answers": [("I run fully on this laptop. My ears are two speech models, Whisper and Parakeet. My voice is called "
                     "Supertonic. And my thinking brain is a small model called Gemma. I need the internet only to play "
                     "songs, to open websites and to search.",
                     "मैं पूरी तरह इसी laptop पर चलता हूँ। मेरे कान दो models हैं, Whisper और Parakeet। मेरी आवाज़ का नाम "
                     "Supertonic है। और मेरा सोचने वाला दिमाग Gemma नाम का एक छोटा model है। Internet मुझे सिर्फ़ गाने चलाने, "
                     "websites खोलने और search करने के लिए चाहिए।")]},
    "mimic": {
        "say": [],
        "answers": [("No, I can't copy your voice. I have one voice of my own, and I keep no recording of yours.",
                     "नहीं, मैं आपकी आवाज़ की नकल नहीं कर सकता। मेरी अपनी एक ही आवाज़ है, और आपकी आवाज़ मैं record नहीं करता।")]},
    "notes where": {
        "say": [],
        "answers": [("Your notes are in a file called Jarvis Notes, in your Documents folder. Say: read my notes. "
                     "Or say: open your notes.",
                     "आपके notes, Jarvis Notes नाम की file में हैं, जो आपके Documents folder में है। बोलिए: read my notes. "
                     "या बोलिए: open your notes.")]},
}

JOKES = {
    "en": ["Why did the computer go to the doctor? Because it had a virus.",
           "Why was the math book sad? Because it had too many problems.",
           "What do you call a bear with no teeth? A gummy bear.",
           "Why did the student eat his homework? Because the teacher said it was a piece of cake.",
           "Why don't scientists trust atoms? Because they make up everything.",
           "What did one wall say to the other wall? I will meet you at the corner.",
           "Why did the phone wear glasses? Because it lost its contacts.",
           "Why can't your nose be twelve inches long? Because then it would be a foot.",
           "Why do bees have sticky hair? Because they use honeycombs.",
           "What do you call a sleeping dinosaur? A dino snore."],
    "hi": ["टीचर ने पूछा, सबसे ज़्यादा नकल कौन करता है? छात्र बोला, photocopy machine, sir!",
           "पप्पू ने डॉक्टर से कहा, मुझे भूलने की बीमारी है। डॉक्टर ने पूछा, कब से? पप्पू बोला, क्या कब से?",
           "मम्मी बोली, बेटा उठ जा, सूरज कब का निकल आया। बेटा बोला, तो क्या हुआ, वह सोता भी तो मुझसे पहले है।",
           "एक मच्छर ने दूसरे से कहा, आज मुझे बहुत तालियाँ मिलीं। दूसरा बोला, पागल, वे तुझे मारने की कोशिश कर रहे थे।",
           "Computer को ठंड क्यों लगती है? क्योंकि उसकी windows हमेशा खुली रहती हैं।",
           "पप्पू exam में खाली copy देकर आ गया। टीचर ने पूछा, यह क्या है? पप्पू बोला, sir, सवाल इतने अच्छे थे कि मैं उन्हें ख़राब नहीं करना चाहता था।",
           "टीचर ने कहा, जो बच्चा मेरे सवाल का जवाब देगा, उसे मैं घर जाने दूँगी। पप्पू ने bag बाहर फेंक दिया। टीचर ने पूछा, bag किसने फेंका? पप्पू बोला, मैंने, अब मैं घर जा रहा हूँ।",
           "पापा ने पूछा, बेटा result कैसा आया? बेटा बोला, पापा, principal का बेटा fail हो गया। पापा बोले, और तुम? बेटा बोला, मैं principal का बेटा थोड़ी हूँ, पर result वही है।"],
}

FACTS = {
    "en": ["Honey never goes bad. Honey that is thousands of years old can still be eaten.",
           "An octopus has three hearts.",
           "A day on Venus is longer than a year on Venus.",
           "Sunlight takes about eight minutes to reach the Earth.",
           "Bananas are berries, but strawberries are not.",
           "A hummingbird is the only bird that can fly backwards.",
           "Sharks are older than trees.",
           "The number zero, as we use it today, was first described in India.",
           "India's Chandrayaan three was the first mission to land near the south pole of the Moon.",
           "Your brain uses about as much power as a small light bulb."],
    "hi": ["शहद कभी ख़राब नहीं होता। हज़ारों साल पुराना शहद भी खाया जा सकता है।",
           "Octopus के three दिल होते हैं।",
           "Venus पर एक दिन, उसके एक साल से भी लंबा होता है।",
           "सूरज की रोशनी को धरती तक पहुँचने में लगभग eight minute लगते हैं।",
           "केला एक berry है, पर strawberry असल में berry नहीं है।",
           "Hummingbird अकेला ऐसा पक्षी है जो पीछे की तरफ़ भी उड़ सकता है।",
           "Shark मछलियाँ पेड़ों से भी पुरानी हैं।",
           "Zero यानी शून्य की खोज भारत में हुई थी।",
           "भारत का Chandrayaan three, चाँद के south pole के पास उतरने वाला पहला mission था।",
           "हमारा दिमाग़ लगभग एक छोटे bulb जितनी बिजली इस्तेमाल करता है।"],
}

# "Sing a song": Jarvis's voice can only talk, so he "sings" his own little rhymes.
SONGS = {
    "en": ["La la la! I am Jarvis, in your laptop I stay. I open your apps, and I play songs all day. "
           "My voice is a little bit robot, it's true. But I sing this small song, only for you!",
           "Okay, here I go. Do, re, mi, fa, so, la, ti, do! That is all the singing a laptop can do. "
           "For a real song, just say: play a song."],
    "hi": ["ला ला ला! मैं Jarvis हूँ, आपका अपना यार। Laptop में रहता हूँ, काम करूँ हज़ार। "
           "सुर मेरा थोड़ा कच्चा है, पर दिल से गाता हूँ हर बार!",
           "सा रे गा मा पा धा नी सा! बस, मेरा गाना इतना ही है। असली गाना सुनना हो, तो बोलिए: कोई गाना चलाओ।"],
}

_last = {}    # the answer used last time for each topic, so Jarvis doesn't repeat himself


def answer(topic, language, name=""):
    """Pick an answer for a small-talk topic, in the language you spoke."""
    if topic == "joke":
        choices = JOKES[language]
    elif topic == "sing":
        choices = SONGS[language]
    elif topic == "fact":
        choices = FACTS[language]
    else:
        choices = [pair[1] if language == "hi" else pair[0] for pair in TALK[topic]["answers"]]
    fresh = [choice for choice in choices if choice != _last.get((topic, language))] or choices
    chosen = random.choice(fresh)
    _last[(topic, language)] = chosen
    return chosen.replace("{name}", ", " + name if name else "")
