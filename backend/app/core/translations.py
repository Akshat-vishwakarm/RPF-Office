"""Local static translations (English, Hindi, Marathi) for RPF Desk sheets, Excel, and PDF exports."""

from typing import Dict

SUPPORTED_LANGUAGES = ("en", "hi", "mr")

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "en": {
        "sheet_tab_name": "DAILY DUTY REGISTER",
        "duty_deployment_prefix": "DUTY DEPLOYMENT OF RPF POST",
        "dt_label": "DT",
        "beat_label": "BEAT",
        "sn_short": "S/N",
        "sn_dot": "S.N",
        "duty_beat_name": "Duty Beat Name",
        "sub_ord_officers": "Sub-Ord. Officers Gen/Other, Duties",
        "night_shift_default": "19:00 TO 07:00",
        "morning_shift_default": "07:00 TO 15:00",
        "evening_shift_default": "15:00 TO 23:00",
        "rest_cr_gh": "Rest + CR + GH",
        "leave_heading": "LEAVE",
        "sick_overstay_heading": "SICK / OVERSTAY",
        "employee_name": "Employee Name",
        "type_period": "Type & Period",
        "status_period": "Status / Period",
        "from_to": "From-To",
        "particulars": "Particulars",
        "ipf": "IPF",
        "si": "SI",
        "asi": "ASI",
        "hc": "HC",
        "ct": "CT",
        "total": "Total",
        "staff_strength_summary": "Staff Strength Summary",
        "generated_by": "RPF Desk Digital Register",
        "page": "Page",
        "monday": "MONDAY",
        "tuesday": "TUESDAY",
        "wednesday": "WEDNESDAY",
        "thursday": "THURSDAY",
        "friday": "FRIDAY",
        "saturday": "SATURDAY",
        "sunday": "SUNDAY",
        "strength.sanctioned": "Sanctioned",
        "strength.present": "Present",
        "strength.rest_cr": "R+CR",
        "strength.leave": "Leave",
        "strength.sick": "Sick",
        "strength.os_absent": "OS/Absent",
        "strength.total_present": "Total Present",
        "beat.Shift In-charge & Roznamcha": "Shift In-charge & Roznamcha",
        "beat.CCTV Control Room": "CCTV Control Room",
        "beat.Lock-up & Arrest Duty": "Lock-up & Arrest Duty",
        "beat.BUD PF 3": "BUD PF 3",
        "beat.BUD PF 1 & 2": "BUD PF 1 & 2",
        "beat.BUD PRS & C&A": "BUD PRS & C&A",
        "beat.BUD Loop Line / FATKA POINT": "BUD Loop Line / FATKA POINT",
        "beat.VGI PFs KYN Side & Siding": "VGI PFs KYN Side & Siding",
        "beat.VGI PFs KJT Side & Siding": "VGI PFs KJT Side & Siding",
        "beat.SHELL Station": "SHELL Station",
        "beat.ABH-BUD Section": "ABH-BUD Section",
        "beat.BUD-SHELU Section / BUD-ABH Sectional Duty": "BUD-SHELU Section / BUD-ABH Sectional Duty",
        "beat.ABH Out Post ULNR STN": "ABH Out Post ULNR STN",
        "beat.Others-BB/etc/RA Raid": "Others-BB/etc/RA Raid",
        "beat.Estb/RSMS/Misc": "Estb/RSMS/Misc",
        "beat.Crime": "Crime",
        "beat.UT/Misc": "UT/Misc",
        "beat.Court": "Court",
        "beat.T C CHECKING": "T C CHECKING",
        "beat.Local Divyang Coach T/E": "Local Divyang Coach T/E",
        "beat.T/E DUTY": "T/E DUTY",
        "beat.Out Stn & Others Duties": "Out Stn & Others Duties",
    },
    "hi": {
        "sheet_tab_name": "DAILY DUTY REGISTER",
        "duty_deployment_prefix": "आरपीएफ पोस्ट ड्यूटी तैनाती",
        "dt_label": "दिनांक",
        "beat_label": "बीट",
        "sn_short": "क्र.",
        "sn_dot": "क्र.",
        "duty_beat_name": "ड्यूटी बीट का नाम",
        "sub_ord_officers": "अधीनस्थ अधिकारी / सामान्य / अन्य ड्यूटी",
        "night_shift_default": "19:00 से 07:00",
        "morning_shift_default": "07:00 से 15:00",
        "evening_shift_default": "15:00 से 23:00",
        "rest_cr_gh": "विश्राम + सीआर + जीएच",
        "leave_heading": "अवकाश",
        "sick_overstay_heading": "बीमार / अतिरिक्त ठहराव",
        "employee_name": "कर्मचारी का नाम",
        "type_period": "प्रकार एवं अवधि",
        "status_period": "स्थिति / अवधि",
        "from_to": "कब से - कब तक",
        "particulars": "विवरण",
        "ipf": "IPF",
        "si": "SI",
        "asi": "ASI",
        "hc": "HC",
        "ct": "CT",
        "total": "कुल",
        "staff_strength_summary": "कर्मचारी संख्या सारांश",
        "generated_by": "आरपीएफ डेस्क डिजिटल रजिस्टर",
        "page": "पृष्ठ",
        "monday": "सोमवार",
        "tuesday": "मंगलवार",
        "wednesday": "बुधवार",
        "thursday": "गुरुवार",
        "friday": "शुक्रवार",
        "saturday": "शनिवार",
        "sunday": "रविवार",
        "strength.sanctioned": "स्वीकृत संख्या",
        "strength.present": "उपस्थित",
        "strength.rest_cr": "विश्राम + सीआर",
        "strength.leave": "अवकाश",
        "strength.sick": "बीमार",
        "strength.os_absent": "ओएस / अनुपस्थित",
        "strength.total_present": "कुल उपस्थित",
        "beat.Shift In-charge & Roznamcha": "शिफ्ट प्रभारी एवं रोजनामचा",
        "beat.CCTV Control Room": "सीसीटीवी नियंत्रण कक्ष",
        "beat.Lock-up & Arrest Duty": "लॉक-अप एवं गिरफ्तारी ड्यूटी",
        "beat.BUD PF 3": "बीयूडी प्लेटफार्म 3",
        "beat.BUD PF 1 & 2": "बीयूडी प्लेटफार्म 1 और 2",
        "beat.BUD PRS & C&A": "बीयूडी पीआरएस एवं सी एंड ए",
        "beat.BUD Loop Line / FATKA POINT": "बीयूडी लूप लाइन / फटका पॉइंट",
        "beat.VGI PFs KYN Side & Siding": "वीजीआई प्लेटफार्म केवाईएन साइड एवं साइडिंग",
        "beat.VGI PFs KJT Side & Siding": "वीजीआई प्लेटफार्म केजेटी साइड एवं साइडिंग",
        "beat.SHELL Station": "शेल स्टेशन",
        "beat.ABH-BUD Section": "एबीएच-बीयूडी सेक्शन",
        "beat.BUD-SHELU Section / BUD-ABH Sectional Duty": "बीयूडी-शेलू सेक्शन / बीयूडी-एबीएच सेक्शनल ड्यूटी",
        "beat.ABH Out Post ULNR STN": "एबीएच आउट पोस्ट यूएलएनआर स्टेशन",
        "beat.Others-BB/etc/RA Raid": "अन्य - बीबी / आदि / आरए रेड",
        "beat.Estb/RSMS/Misc": "स्थापना / आरएसएमएस / विविध",
        "beat.Crime": "अपराध",
        "beat.UT/Misc": "यूटी / विविध",
        "beat.Court": "न्यायालय",
        "beat.T C CHECKING": "टीसी चेकिंग",
        "beat.Local Divyang Coach T/E": "लोकल दिव्यांग कोच टी/ई",
        "beat.T/E DUTY": "टी/ई ड्यूटी",
        "beat.Out Stn & Others Duties": "आउटस्टेशन एवं अन्य ड्यूटी",
    },
    "mr": {
        "sheet_tab_name": "DAILY DUTY REGISTER",
        "duty_deployment_prefix": "आरपीएफ पोस्ट कर्तव्य तैनाती",
        "dt_label": "दिनांक",
        "beat_label": "बीट",
        "sn_short": "अ.क्र.",
        "sn_dot": "अ.क्र.",
        "duty_beat_name": "कर्तव्य बीटचे नाव",
        "sub_ord_officers": "अधीनस्थ अधिकारी / सामान्य / इतर कर्तव्ये",
        "night_shift_default": "19:00 ते 07:00",
        "morning_shift_default": "07:00 ते 15:00",
        "evening_shift_default": "15:00 ते 23:00",
        "rest_cr_gh": "विश्रांती + सीआर + जीएच",
        "leave_heading": "रजा",
        "sick_overstay_heading": "आजारी / जादा मुक्काम",
        "employee_name": "कर्मचाऱ्याचे नाव",
        "type_period": "प्रकार व कालावधी",
        "status_period": "स्थिती / कालावधी",
        "from_to": "पासून - पर्यंत",
        "particulars": "तपशील",
        "ipf": "IPF",
        "si": "SI",
        "asi": "ASI",
        "hc": "HC",
        "ct": "CT",
        "total": "एकूण",
        "staff_strength_summary": "कर्मचारी संख्या सारांश",
        "generated_by": "आरपीएफ डेस्क डिजिटल रजिस्टर",
        "page": "पृष्ठ",
        "monday": "सोमवार",
        "tuesday": "मंगळवार",
        "wednesday": "बुधवार",
        "thursday": "गुरुवार",
        "friday": "शुक्रवार",
        "saturday": "शनिवार",
        "sunday": "रविवार",
        "strength.sanctioned": "मंजूर संख्या",
        "strength.present": "हजर",
        "strength.rest_cr": "विश्रांती + सीआर",
        "strength.leave": "रजा",
        "strength.sick": "आजारी",
        "strength.os_absent": "ओएस / गैरहजर",
        "strength.total_present": "एकूण हजर",
        "beat.Shift In-charge & Roznamcha": "शिफ्ट प्रभारी व रोजनामचा",
        "beat.CCTV Control Room": "सीसीटीव्ही नियंत्रण कक्ष",
        "beat.Lock-up & Arrest Duty": "लॉक-अप व अटक कर्तव्य",
        "beat.BUD PF 3": "बीयूडी फलाट क्र. 3",
        "beat.BUD PF 1 & 2": "बीयूडी फलाट क्र. 1 व 2",
        "beat.BUD PRS & C&A": "बीयूडी पीआरएस व सी अँड ए",
        "beat.BUD Loop Line / FATKA POINT": "बीयूडी लूप लाईन / फटका पॉईंट",
        "beat.VGI PFs KYN Side & Siding": "व्हीजीआय फलाट केवायएन बाजू व सायडिंग",
        "beat.VGI PFs KJT Side & Siding": "व्हीजीआय फलाट केजेटी बाजू व सायडिंग",
        "beat.SHELL Station": "शेल स्थानक",
        "beat.ABH-BUD Section": "एबीएच-बीयूडी विभाग",
        "beat.BUD-SHELU Section / BUD-ABH Sectional Duty": "बीयूडी-शेलू विभाग / बीयूडी-एबीएच विभागीय कर्तव्य",
        "beat.ABH Out Post ULNR STN": "एबीएच आउट पोस्ट यूएलएनआर स्थानक",
        "beat.Others-BB/etc/RA Raid": "इतर - बीबी / इ. / आरए रेड",
        "beat.Estb/RSMS/Misc": "आस्थापना / आरएसएमएस / संकीर्ण",
        "beat.Crime": "गुन्हे",
        "beat.UT/Misc": "यूटी / संकीर्ण",
        "beat.Court": "न्यायालय",
        "beat.T C CHECKING": "टीसी तपासणी",
        "beat.Local Divyang Coach T/E": "लोकल दिव्यांग डबा टी/ई",
        "beat.T/E DUTY": "टी/ई कर्तव्य",
        "beat.Out Stn & Others Duties": "आउटस्टेशन व इतर कर्तव्ये",
    },
}


def normalize_lang(lang: str | None) -> str:
    if lang and lang.lower() in SUPPORTED_LANGUAGES:
        return lang.lower()
    return "en"


def t(lang: str, key: str, default: str = "") -> str:
    locale = TRANSLATIONS.get(normalize_lang(lang), TRANSLATIONS["en"])
    if key in locale:
        return locale[key]
    if key in TRANSLATIONS["en"]:
        return TRANSLATIONS["en"][key]
    return default or key


def translate_weekday(lang: str, day_name: str) -> str:
    norm = normalize_lang(lang)
    key = day_name.strip().lower()
    if norm == "en":
        return day_name.upper()
    return t(norm, key, day_name)


def translate_beat_name(lang: str, beat_name: str) -> str:
    norm = normalize_lang(lang)
    if norm == "en":
        return beat_name
    return t(norm, f"beat.{beat_name}", beat_name)


def translate_particular(lang: str, key: str, fallback: str) -> str:
    norm = normalize_lang(lang)
    if norm == "en":
        return fallback
    return t(norm, f"strength.{key}", fallback)
