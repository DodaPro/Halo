# -*- coding: utf-8 -*-
"""Halo — UI strings, Arabic + English. The user picks the language;
every visible string goes through t() so nothing is hard-coded."""

STRINGS = {
    "app_name":        {"ar": "Halo — محوّل الملفات", "en": "Halo — File Converter"},
    "drop_here":       {"ar": "اسحب ملفاتك هنا\nأو اضغط لاختيارها", "en": "Drop your files here\nor click to browse"},
    "add_files":       {"ar": "إضافة ملفات", "en": "Add files"},
    "convert_all":     {"ar": "تحويل الكل", "en": "Convert all"},
    "clear_done":      {"ar": "مسح المنتهي", "en": "Clear finished"},
    "settings":        {"ar": "الإعدادات", "en": "Settings"},
    "to":              {"ar": "إلى", "en": "to"},
    "remove":          {"ar": "إزالة", "en": "Remove"},
    "cancel":          {"ar": "إلغاء", "en": "Cancel"},
    "jobs":            {"ar": "المهام", "en": "Jobs"},
    "status_queued":   {"ar": "في الانتظار", "en": "Queued"},
    "status_running":  {"ar": "جارٍ التحويل…", "en": "Converting…"},
    "status_done":     {"ar": "تم ✔", "en": "Done ✔"},
    "status_failed":   {"ar": "فشل", "en": "Failed"},
    "status_cancelled": {"ar": "أُلغيت", "en": "Cancelled"},
    "unsupported":     {"ar": "صيغة غير مدعومة بعد", "en": "Unsupported format (yet)"},
    "language":        {"ar": "اللغة", "en": "Language"},
    "theme":           {"ar": "المظهر", "en": "Theme"},
    "theme_dark":      {"ar": "غامق", "en": "Dark"},
    "theme_light":     {"ar": "فاتح", "en": "Light"},
    "activation_key":  {"ar": "زر تفعيل الدائرة", "en": "Radial activation key"},
    "autostart":       {"ar": "التشغيل مع ويندوز", "en": "Start with Windows"},
    "output_mode":     {"ar": "مكان الحفظ", "en": "Output location"},
    "output_same":     {"ar": "بجانب الملف الأصلي", "en": "Next to the original"},
    "output_fixed":    {"ar": "مجلد ثابت", "en": "Fixed folder"},
    "choose_folder":   {"ar": "اختيار…", "en": "Choose…"},
    "notify_done":     {"ar": "إشعار عند انتهاء كل تحويل", "en": "Notify when a conversion finishes"},
    "svg_quality":     {"ar": "جودة تحويل SVG", "en": "SVG conversion quality"},
    "q_fast":          {"ar": "سريع", "en": "Fast"},
    "q_balanced":      {"ar": "متوازن", "en": "Balanced"},
    "q_high":          {"ar": "تفاصيل عالية", "en": "High detail"},
    "svg_hint":        {"ar": "التتبع إلى SVG يناسب الشعارات والرسومات المسطحة. الصور الفوتوغرافية تتحول إلى تقريب مسطح الألوان — «تفاصيل عالية» أنعم لكن أبطأ وملفها أكبر بكثير.", "en": "SVG tracing suits logos and flat artwork. Photographs become a flat-colour approximation — High detail is smoother but slower and its file is much larger."},
    "svg_photo_warn":  {"ar": "تنبيه: هذه صورة فوتوغرافية التفاصيل — نتيجة SVG ستكون تقريبية ومسطحة الألوان، والنجوم والتدرجات الدقيقة ستضيع. جرّب «تفاصيل عالية» من الإعدادات لنتيجة أنعم.", "en": "Note: this image is photographically detailed — its SVG will be an approximate, flat-colour version; fine stars and gradients will be lost. Try High detail in Settings for a smoother result."},
    "office_engine":   {"ar": "محرك الأوفيس", "en": "Office engine"},
    "office_ms":       {"ar": "Microsoft Office: متاح", "en": "Microsoft Office: available"},
    "office_libre":    {"ar": "LibreOffice: متاح", "en": "LibreOffice: available"},
    "office_none":     {"ar": "لا يوجد أوفيس مثبت — الجداول تعمل بالمحرك المدمج، وباقي تحويلات المستندات تحتاج Microsoft Office أو LibreOffice", "en": "No Office suite installed — spreadsheets use the built-in engine; other document conversions need Microsoft Office or LibreOffice"},
    "download_libre":  {"ar": "تنزيل LibreOffice", "en": "Download LibreOffice"},
    "open":            {"ar": "فتح Halo", "en": "Open Halo"},
    "quit":            {"ar": "خروج", "en": "Quit"},
    "done_notify":     {"ar": "اكتمل التحويل", "en": "Conversion finished"},
    "tray_tip":        {"ar": "Halo شغال في الخلفية — اضغط مرتين للفتح", "en": "Halo is running in the tray — double-click to open"},
    "open_output":     {"ar": "فتح الناتج", "en": "Open output"},
}

_lang = "ar"


def set_language(lang):
    global _lang
    _lang = lang if lang in ("ar", "en") else "ar"


def language():
    return _lang


def t(key):
    entry = STRINGS.get(key, {})
    return entry.get(_lang) or entry.get("en") or key
