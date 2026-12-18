// Avakahada naming syllables by sign: https://sanatanbodh.in/en/panchang/naam-se-rashi/
const NAME_SOUNDS = [
  ["Aries", "chu che cho la li lu le lo a", "चू चे चो ला ली लू ले लो अ"],
  ["Taurus", "i u e o va vi vu ve vo ba bi bu be bo ai au", "ई उ ए ओ वा वी वू वे वो बा बी बू बे बो"],
  ["Gemini", "ka ki ku gha nga chha ke ko ha", "का की कू घ ङ छ के को हा"],
  ["Cancer", "hi hu he ho da di du de do", "ही हू हे हो डा डी डू डे डो"],
  ["Leo", "ma mi mu me mo ta ti tu te", "मा मी मू मे मो टा टी टू टे"],
  ["Virgo", "to pa pi pu sha na tha pe po", "टो पा पी पू ष ण ठ पे पो"],
  ["Libra", "ra ri ru re ro ta ti tu te", "रा री रू रे रो ता ती तू ते"],
  ["Scorpio", "to na ni nu ne no ya yi yu", "तो ना नी नू ने नो या यी यू"],
  ["Sagittarius", "ye yo bha bhi bhu dha pha bhe", "ये यो भा भी भू धा फा ढा भे"],
  ["Capricorn", "bho ja ji khi khu khe kho ga gi", "भो जा जी खी खू खे खो गा गी"],
  ["Aquarius", "gu ge go sa si su se so da sha shi shu she sho", "गू गे गो सा सी सू से सो दा"],
  ["Pisces", "di du tha jha nya de do cha chi", "दी दू थ झ ञ दे दो चा ची"],
];

const HINDI_ALIASES: Record<string, string> = {
  "आ": "अ", "इ": "ई", "ऊ": "उ", "ऐ": "ए", "औ": "ओ", "ॐ": "ओ",
  "ा": "", "ि": "ी", "ु": "ू", "ै": "े", "ौ": "ो", "श": "स",
};

function normalizeHindiSound(sound: string) {
  return Array.from(sound, (letter) => HINDI_ALIASES[letter] ?? letter).join("");
}

const devanagariSounds = NAME_SOUNDS.flatMap(([sign, , sounds]) => sounds.split(" ").map((sound) => ({
  sign, sound: normalizeHindiSound(sound),
})));
const latinSounds = NAME_SOUNDS.flatMap(([sign, sounds]) => sounds.split(" ").map((sound) => ({ sign, sound })));

export function findNameRashi(input: string): { sound: string; signs: string[] } {
  const name = input.trim().normalize("NFC").toLowerCase();
  const hindiSound = name.match(/^[\u0904-\u0939]\u093c?[\u093e-\u094c]?|^ॐ/u)?.[0];
  if (hindiSound) {
    const matches = devanagariSounds.filter(({ sound }) => sound === normalizeHindiSound(hindiSound));
    return { sound: hindiSound, signs: [...new Set(matches.map(({ sign }) => sign))] };
  }
  const roman = name.replace(/([aiu])\1/g, "$1").replace(/ee/g, "i").replace(/oo/g, "u");
  const matches = latinSounds.filter(({ sound }) => roman.startsWith(sound));
  const length = Math.max(0, ...matches.map(({ sound }) => sound.length));
  return {
    sound: roman.slice(0, length),
    signs: [...new Set(matches.filter(({ sound }) => sound.length === length).map(({ sign }) => sign))],
  };
}
