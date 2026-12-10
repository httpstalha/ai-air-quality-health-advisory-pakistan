"""Health advisory text per AQI category, in English and Roman Urdu.

Roman Urdu is used deliberately (never Urdu script) so the messages are
readable on any phone keyboard and easy to forward on WhatsApp.

IMPORTANT: this is general public-health guidance based on the US EPA
category descriptions. It is NOT medical advice. People with symptoms or
existing conditions should consult a doctor, and everyone should follow
official local guidance (e.g. provincial EPA / PDMA smog advisories).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .aqi import CATEGORIES, category_for_aqi

GROUPS: dict[str, str] = {
    "general": "General public",
    "children": "Children",
    "elderly": "Elderly people",
    "respiratory": "Asthma / respiratory patients",
    "outdoor_workers": "Outdoor workers",
}

# Advice keyed by category name. Every category covers every group so the
# API/CLI/UI can always answer "what should *I* do today?".
_ADVICE: dict[str, dict] = {
    "Good": {
        "headline_en": "Air quality is good. Enjoy outdoor activities.",
        "headline_roman_urdu": "Hawa achi hai. Bahir ki activities aram se karein.",
        "mask_en": "No mask needed for air quality reasons.",
        "mask_roman_urdu": "Hawa ki wajah se mask ki zaroorat nahi.",
        "indoor_en": "Open windows for fresh air; no purifier needed.",
        "indoor_roman_urdu": "Khirkian khol kar taza hawa aane dein; purifier ki zaroorat nahi.",
        "school_en": "Schools and outdoor sports can run as normal.",
        "school_roman_urdu": "School aur bahir ke khel mamul ke mutabiq chal sakte hain.",
        "groups": {
            "general": "Outdoor exercise, walks and sports are fine.",
            "children": "Children can play outside normally.",
            "elderly": "No special precautions needed.",
            "respiratory": "No special precautions; keep your usual inhaler routine.",
            "outdoor_workers": "Normal outdoor work is fine.",
        },
    },
    "Moderate": {
        "headline_en": "Air quality is acceptable; unusually sensitive people should watch for symptoms.",
        "headline_roman_urdu": "Hawa qabil-e-qabool hai; bohat hassas log alamat par nazar rakhein.",
        "mask_en": "Mask optional; sensitive people may wear one near traffic.",
        "mask_roman_urdu": "Mask ikhtiyari hai; hassas log traffic ke qareeb pehen sakte hain.",
        "indoor_en": "Ventilate normally; avoid indoor smoke (cigarettes, open burning).",
        "indoor_roman_urdu": "Mamul ki hawa aane dein; ghar ke andar dhuwan (cigarette, khuli aag) se bachein.",
        "school_en": "Schools open as normal; sensitive children should take it easy at PE.",
        "school_roman_urdu": "School mamul se khulein; hassas bachay PE mein ehtiyat karein.",
        "groups": {
            "general": "Outdoor activity is fine for most people.",
            "children": "Outdoor play is fine; watch sensitive children for coughing.",
            "elderly": "Light outdoor activity is fine; rest if you feel breathless.",
            "respiratory": "Reduce prolonged heavy exertion outdoors if symptoms appear.",
            "outdoor_workers": "Normal work is fine; take breaks away from traffic dust.",
        },
    },
    "Unhealthy for Sensitive Groups": {
        "headline_en": "Sensitive groups may feel effects; the general public is less likely to be affected.",
        "headline_roman_urdu": "Hassas logon ko asar ho sakta hai; aam logon par asar kam mumkin hai.",
        "mask_en": "Sensitive groups: wear a well-fitted N95/KN95 outdoors, especially near traffic.",
        "mask_roman_urdu": "Hassas log bahir, khaas tor par traffic ke qareeb, sahi fit wala N95/KN95 mask pehnein.",
        "indoor_en": "Keep windows closed during peak smog hours; run a HEPA purifier if you have one.",
        "indoor_roman_urdu": "Smog ke peak hours mein khirkian band rakhein; HEPA purifier hai to chalain.",
        "school_en": "Sensitive children should move PE indoors; others can play with shorter, lighter sessions.",
        "school_roman_urdu": "Hassas bachon ki PE andar karain; baqi bachay mukhtasir aur halki activity karein.",
        "groups": {
            "general": "Most people can be active outdoors; take more breaks during heavy exertion.",
            "children": "Shorten outdoor play; move intense games indoors.",
            "elderly": "Reduce prolonged or heavy outdoor exertion; walk in the morning/evening lull.",
            "respiratory": "Reduce prolonged or heavy exertion; keep reliever inhaler with you and follow your action plan.",
            "outdoor_workers": "Rotate heavy tasks, take indoor breaks, and wear an N95 in dusty areas.",
        },
    },
    "Unhealthy": {
        "headline_en": "Everyone may begin to feel health effects; sensitive groups may feel more serious effects.",
        "headline_roman_urdu": "Har kisi ko sehat par asar mehsoos ho sakta hai; hassas logon ko zyada asar ho sakta hai.",
        "mask_en": "Wear a well-fitted N95/KN95 outdoors. A loose cloth/surgical mask gives little PM2.5 protection.",
        "mask_roman_urdu": "Bahir sahi fit wala N95/KN95 mask pehnein. Dheela kapray/surgical mask PM2.5 se bohat kam bachata hai.",
        "indoor_en": "Keep windows and doors closed; run a HEPA purifier; avoid frying/burning indoors; wet-mop dust instead of dry sweeping.",
        "indoor_roman_urdu": "Khirkian darwazay band rakhein; HEPA purifier chalain; andar talna/jalana kam karein; khushk jharu ki jagah geela pocha lagain.",
        "school_en": "Move PE and outdoor assemblies indoors; consider shorter outdoor breaks.",
        "school_roman_urdu": "PE aur bahir ki assembly andar karain; bahir ke breaks mukhtasir rakhein.",
        "groups": {
            "general": "Reduce prolonged or heavy outdoor exertion; move exercise indoors.",
            "children": "Avoid prolonged outdoor play; keep play indoors where possible.",
            "elderly": "Stay indoors as much as possible; avoid outdoor exertion.",
            "respiratory": "Avoid outdoor exertion; follow your asthma action plan and seek care if symptoms worsen.",
            "outdoor_workers": "Wear an N95 at all times outdoors; employers should shorten shifts and add indoor rest breaks.",
        },
    },
    "Very Unhealthy": {
        "headline_en": "Health alert: the risk of health effects is increased for everyone.",
        "headline_roman_urdu": "Sehat ka alert: har kisi ke liye sehat ke asraat ka khatra barh gaya hai.",
        "mask_en": "N95/KN95 is essential outdoors; minimise time outside even with a mask.",
        "mask_roman_urdu": "Bahir N95/KN95 lazmi hai; mask ke bawajood bahir ka waqt kam se kam rakhein.",
        "indoor_en": "Seal gaps around windows/doors if you can; HEPA purifier on high; create one clean-air room for sleeping.",
        "indoor_roman_urdu": "Khirkion/darwazon ke khala band karein; HEPA purifier tez chalain; sonay ke liye ek saaf-hawa wala kamra banain.",
        "school_en": "Cancel outdoor activities; schools should consider closure per official smog guidance.",
        "school_roman_urdu": "Bahir ki activities band karain; school bandish ka faisla sarkari smog hidayat ke mutabiq karein.",
        "groups": {
            "general": "Avoid prolonged or heavy outdoor exertion; stay indoors where possible.",
            "children": "Keep children indoors; no outdoor play.",
            "elderly": "Stay indoors; avoid all outdoor exertion.",
            "respiratory": "Stay indoors in the cleanest room; seek medical advice promptly if symptoms increase.",
            "outdoor_workers": "Non-essential outdoor work should pause; essential workers need fit-tested N95s and short rotations.",
        },
    },
    "Hazardous": {
        "headline_en": "Health warning of emergency conditions: everyone is more likely to be affected.",
        "headline_roman_urdu": "Hungami surat-e-haal ki warning: har kisi ke mutasir honay ka imkaan zyada hai.",
        "mask_en": "Do not go out without a well-fitted N95/KN95; even then, keep trips as short as possible.",
        "mask_roman_urdu": "Sahi fit walay N95/KN95 ke baghair bahir na jain; mask ke sath bhi safar mukhtasir rakhein.",
        "indoor_en": "Stay indoors, seal the home as well as possible, HEPA purifier on maximum, avoid all indoor smoke sources.",
        "indoor_roman_urdu": "Ghar ke andar rahein, ghar ko jitna ho sakay seal karein, HEPA purifier maximum par chalain, andar dhuwan bilkul na karein.",
        "school_en": "Schools should be closed / online per official emergency guidance.",
        "school_roman_urdu": "School band ya online honay chahiyein, sarkari hungami hidayat ke mutabiq.",
        "groups": {
            "general": "Avoid all outdoor exertion; stay indoors.",
            "children": "Keep children indoors at all times.",
            "elderly": "Stay indoors; ask family/neighbours to bring essentials.",
            "respiratory": "Stay in your cleanest indoor room; contact your doctor early if breathing worsens.",
            "outdoor_workers": "Stop non-essential outdoor work; essential work only with fit-tested respirators and medical oversight.",
        },
    },
}


@dataclass
class Advisory:
    aqi: int
    category: str
    colour: str
    colour_hex: str
    headline_en: str
    headline_roman_urdu: str
    mask_en: str
    mask_roman_urdu: str
    indoor_en: str
    indoor_roman_urdu: str
    school_en: str
    school_roman_urdu: str
    group_guidance: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "aqi": self.aqi,
            "category": self.category,
            "colour": self.colour,
            "colour_hex": self.colour_hex,
            "headline_en": self.headline_en,
            "headline_roman_urdu": self.headline_roman_urdu,
            "mask_en": self.mask_en,
            "mask_roman_urdu": self.mask_roman_urdu,
            "indoor_en": self.indoor_en,
            "indoor_roman_urdu": self.indoor_roman_urdu,
            "school_en": self.school_en,
            "school_roman_urdu": self.school_roman_urdu,
            "group_guidance": dict(self.group_guidance),
            "disclaimer": (
                "General guidance only, not medical advice. Consult a doctor "
                "for personal health decisions and follow official local "
                "smog advisories."
            ),
        }


def get_advisory(aqi: float) -> Advisory:
    """Full advisory for an AQI value."""
    category = category_for_aqi(aqi)
    advice = _ADVICE[category.name]
    return Advisory(
        aqi=max(0, min(500, int(round(aqi)))),
        category=category.name,
        colour=category.colour,
        colour_hex=category.colour_hex,
        headline_en=advice["headline_en"],
        headline_roman_urdu=advice["headline_roman_urdu"],
        mask_en=advice["mask_en"],
        mask_roman_urdu=advice["mask_roman_urdu"],
        indoor_en=advice["indoor_en"],
        indoor_roman_urdu=advice["indoor_roman_urdu"],
        school_en=advice["school_en"],
        school_roman_urdu=advice["school_roman_urdu"],
        group_guidance=dict(advice["groups"]),
    )


def guidance_for_group(aqi: float, group: str) -> str:
    """One-line guidance for a specific group at a given AQI."""
    key = group.strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "asthma": "respiratory",
        "patients": "respiratory",
        "kids": "children",
        "child": "children",
        "seniors": "elderly",
        "workers": "outdoor_workers",
        "public": "general",
    }
    key = aliases.get(key, key)
    if key not in GROUPS:
        raise ValueError(f"Unknown group {group!r}; expected one of {sorted(GROUPS)}")
    return get_advisory(aqi).group_guidance[key]


def all_categories() -> list[dict]:
    """Category bands with headlines, for legends / UI tables."""
    rows = []
    for category in CATEGORIES:
        advice = _ADVICE[category.name]
        rows.append(
            {
                "category": category.name,
                "roman_urdu_name": category.roman_urdu_name,
                "aqi_low": category.low,
                "aqi_high": category.high,
                "colour": category.colour,
                "colour_hex": category.colour_hex,
                "headline_en": advice["headline_en"],
                "headline_roman_urdu": advice["headline_roman_urdu"],
            }
        )
    return rows
