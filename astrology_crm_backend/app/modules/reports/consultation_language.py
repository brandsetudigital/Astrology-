"""English and Roman-script Hinglish copy for the direct Kundli consultation."""

from typing import Literal


class ConsultationLanguage:
    def __init__(self, code: Literal["hi", "en", "hinglish"]) -> None:
        self.code = code

    def __call__(self, hindi: str, english: str, hinglish: str) -> str:
        return {"hi": hindi, "en": english, "hinglish": hinglish}[self.code]


PERIOD_COPY = {
    "Sun": ("Clarify your role", "Name one decision you own and show an example of your contribution.",
            "Apni zimmedari saaf karein", "Ek faisla likhein jo aapke haath mein hai aur apne kaam ki ek misaal dikhayein."),
    "Moon": ("Strengthen routines and support", "Set time aside for work and home. Ask someone you trust for specific help.",
             "Routine aur saath mazboot karein", "Kaam aur ghar ka samay tay karein. Kisi bharosemand insaan se ek khaas madad maangein."),
    "Mars": ("Move stalled work forward", "Choose one task you can start this week. Revisit major commitments after the pressure eases.",
             "Atka kaam aage badhayein", "Ek kaam chunein jo is hafte shuru ho sake. Bade faisle ko dabaav kam hone par phir dekhein."),
    "Mercury": ("Communication, learning and written agreements", "Prepare for one important conversation. Write down the next step and who owns it.",
                "Baatcheet, seekh aur likhit samjhaute", "Ek zaroori baat ki taiyari karein. Agla kadam aur uski zimmedari likhkar saanjha karein."),
    "Jupiter": ("Seek advice before expanding", "Ask an experienced person to review your options. Test the idea on a small scale.",
                "Aage badhne se pehle salah lein", "Kisi anubhavi insaan se apna vikalp parakhwayein. Pehle chhote star par aazmayein."),
    "Venus": ("Cooperation and balance in relationships", "Discuss expectations openly. Check the time and cost before committing.",
              "Rishton mein sahyog aur santulan", "Apni ummeedon par khulkar baat karein. Vaada karne se pehle samay aur kharch dekhein."),
    "Saturn": ("Steady effort and existing commitments", "Pick your most important unfinished task and check it on the same day each week.",
               "Niyamit mehnat aur purani zimmedariyan", "Sabse zaroori atka hua kaam chunein aur har hafte ek hi din uski pragati dekhein."),
    "Rahu": ("Test new options on a small scale", "Check the claims and terms behind a new opportunity. Use a small trial before deciding.",
             "Naya mauka chhote star par parakhein", "Naye mauke ke daave aur shartein dekhein. Faisle se pehle chhoti koshish karein."),
    "Ketu": ("Let go of a low-priority commitment", "Choose one obligation you can reduce to make room for a more important goal.",
             "Kam zaroori kaam kam karein", "Ek aisi zimmedari chunein jise kam karke zaroori kaam ke liye samay nikle."),
}

HOUSE_COPY = (
    ("", "", "", ""),
    ("initiative and responsibility", "apni pahal aur zimmedari", "Did you take a decision on your own for the first time?", "Kya aapne pehli baar koi faisla khud liya?"),
    ("speech and resources", "bolchaal aur saadhan", "Did your income or responsibility for household spending change?", "Kya kamai ya ghar ke kharch ki zimmedari badli?"),
    ("communication and skills", "baatcheet aur hunar", "Did you learn a skill, change how you work, or have an important conversation?", "Kya aapne koi hunar seekha, kaam ka tareeka badla ya zaroori baat ki?"),
    ("home and stability", "ghar aur sthirta", "Did your home, living arrangements or family responsibilities change?", "Kya ghar, rehne ki jagah ya parivar ki zimmedari badli?"),
    ("learning and creative work", "seekh aur rachnatmak kaam", "Did study, an exam or a project you cared about take up more time?", "Kya padhai, exam ya pasand ke kaam par zyada dhyaan gaya?"),
    ("regular effort and problem-solving", "niyamit mehnat aur dikkat suljhana", "Did daily pressure increase, or did regular effort clear a problem?", "Kya roz ka dabaav badha ya niyamit mehnat se koi atka kaam suljha?"),
    ("partnerships and agreements", "saajhedari aur samjhaute", "Did the terms of a relationship, partnership or agreement change?", "Kya kisi rishte, saajhedari ya samjhaute ki shartein badli?"),
    ("adjusting to change and looking deeper", "badlaav samajhna aur naya plan banana", "Did an unexpected change make you rethink a plan?", "Kya achanak badlaav ke baad aapko naya plan banana pada?"),
    ("guidance and further learning", "salah aur aage ki seekh", "Did a teacher, trip or course help you choose a new direction?", "Kya kisi teacher, safar ya padhai ne aapko nayi disha dikhayi?"),
    ("work and public responsibilities", "kaam aur logon ke saamne zimmedari", "Did your role, manager or the expectations on you change?", "Kya aapki role, manager ya aapse rakhi ummeedein badli?"),
    ("networks, teams and results", "contacts, team aur nateeje", "Did a friend, team or contact open a new path at work?", "Kya kisi dost, team ya contact se kaam ka naya rasta khula?"),
    ("private time and boundaries", "apna samay aur seemayein", "Do you recall working away, taking a decision alone, or higher spending?", "Kya door se kaam, akele liya faisla ya badha kharch yaad hai?"),
)

CAREER_COPY = (
    ("", ""), ("a role where you take initiative", "jahan aap khud pahal kar sakein"),
    ("speaking, selling or handling resources", "baat karna, bechna ya saadhan sambhalna"),
    ("writing, teaching or demonstrating a skill", "likhna, samjhana ya hunar dikhana"),
    ("work tied to property, home or stable systems", "ghar, zameen ya pakke dhaanche se juda kaam"),
    ("learning, teaching or creating something new", "seekhna, sikhana ya kuch naya banana"),
    ("solving a team's day-to-day problems", "team ki roz ki dikkatein suljhana"),
    ("working directly with customers or partners", "customers ya partners ke saath seedha kaam"),
    ("research or managing difficult changes", "research ya mushkil badlaav sambhalna"),
    ("advising, training or learning in a new field", "salah dena, training ya naye kshetra mein seekhna"),
    ("clear ownership and visible results", "saaf zimmedari aur dikhne wale nateeje"),
    ("working with teams, networks or large customer groups", "team, network ya bade customer group ke saath kaam"),
    ("working behind the scenes, remotely or with institutions", "parde ke peeche, door se ya sanstha ke saath kaam"),
)

RELATIONSHIP_COPY = (
    ("", ""), ("say what you need and where you stand", "apni jagah aur zaroorat khulkar batayein"),
    ("talk about money and family expectations", "paise aur parivar ki ummeedon par baat karein"),
    ("ask directly before assuming", "andaaza lagane se pehle seedhi baat karein"),
    ("decide together how to use home and private time", "ghar aur apne samay par milkar faisla karein"),
    ("plan time you enjoy spending together", "saath achha samay bitane ka plan banayein"),
    ("share everyday tasks and responsibilities", "roz ke kaam aur zimmedariyan baantein"),
    ("give both people a say in decisions", "faislon mein dono ko barabar jagah dein"),
    ("talk about trust and personal boundaries", "bharose aur niji seemaon par baat karein"),
    ("listen to each other's values and long-term plans", "ek doosre ke moolyon aur lambe plan ko sunein"),
    ("clarify expectations around work and home", "kaam aur ghar ki ummeedein saaf karein"),
    ("balance friends and plans you share", "doston aur saanjhe plans ke beech samay baantein"),
    ("understand each other's need for time alone", "ek doosre ko akele samay ki zaroorat samjhein"),
)

ROMAN_PLANETS = ("Surya", "Chandra", "Budh", "Shukra", "Mangal", "Guru", "Shani", "Rahu", "Ketu")
ROMAN_SIGNS = ("Mesh", "Vrishabh", "Mithun", "Kark", "Singh", "Kanya", "Tula", "Vrishchik", "Dhanu", "Makar", "Kumbh", "Meen")

ACTION_COPY = {
    "work": ("Prepare two examples of your work and set a review date.", "Kaam ki do misaalein taiyar karein aur review ki tareekh rakhein."),
    "business": ("Record three customer conversations and the result of one small paid trial.",
                 "Teen customers se baat aur ek chhote paid trial ka nateeja likhein."),
    "relationships": ("Agree on one step together and set a date to check how it went.",
                      "Milkar ek kadam chunein aur use dobara dekhne ki tareekh rakhein."),
    "money": ("List the payments due over the next four weeks.", "Agle chaar hafton ke payments ki list banayein."),
}

ROMAN_PRACTICES = {
    "MANTRA_HANUMAN_CHALISA_MARS": "Subah shaant jagah baithkar Hanuman Chalisa ka paath karein.",
    "MANTRA_SHANI_SEVA": "Shanivaar ko Shani mantra ka jap karein. Buzurgon ya zarooratmand logon ki seva apni haisiyat se karein.",
    "MANTRA_GURU_DAAN": "Guruvaar ko apne guru ya kisi senior ka aabhaar jatayein. Ichchha ho to kisi vidyarthi ko kitab ya copy dein.",
    "MANTRA_CHANDRA_KEMADRUMA": "Somvaar ko Shivling par saaf jal chadhayein. Samay mile to shaant baithkar jap karein.",
    "MANTRA_RAHU_KETU_SHANTI": "Apni suvidha se Om Namah Shivaya ka jap karein. Ichchha ho to pakshiyon ke liye saaf paani rakhein.",
    "VRAT_BUDH_GREEN_SEVA": "Budhvaar ko Ganesh mantra ka jap karein. Ichchha ho to apni haisiyat se daan ya seva karein.",
    "HAVAN_GAYATRI_NAVGRAHA_HOME": "Parivar ke saath Navagraha ka smaran kar sakte hain. Havan ki zaroorat nahin hai.",
}

ROMAN_PRACTICE_TIMES = {
    "MANTRA_HANUMAN_CHALISA_MARS": "Mangalvaar, subah",
    "MANTRA_SHANI_SEVA": "Shanivaar, shaam",
    "MANTRA_GURU_DAAN": "Guruvaar, subah",
    "MANTRA_CHANDRA_KEMADRUMA": "Somvaar, subah",
    "MANTRA_RAHU_KETU_SHANTI": "Roz, apni suvidha se",
    "VRAT_BUDH_GREEN_SEVA": "Budhvaar, subah",
    "HAVAN_GAYATRI_NAVGRAHA_HOME": "Purnima ya Sankranti",
}

ROMAN_COLORS = {
    "Gold": "Sunahra", "Saffron": "Kesariya", "Light Yellow": "Halka peela",
    "White": "Safed", "Cream": "Cream", "Silver": "Chaandi jaisa",
    "Yellow": "Peela", "Orange": "Narangi", "Rose": "Gulabi",
    "Electric Blue": "Chamkila neela", "Grey": "Grey", "Khaki": "Khaki",
    "Emerald Green": "Panna hara", "Light Grey": "Halka grey", "Light Blue": "Halka neela",
    "Pink": "Gulabi", "Light Green": "Halka hara", "Pale Yellow": "Feeka peela",
    "Dark Blue": "Gehra neela", "Black": "Kaala", "Purple": "Baingani", "Red": "Laal", "Coral": "Moonga rang",
}
