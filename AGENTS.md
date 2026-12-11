# AGENTS.md — reminder-app

এই রিপোর অপারেটিং ম্যানুয়াল। Pip (এজেন্ট) এবং মানুষ — দুজনের জন্যই।

## অ্যাপটা কী

**Light Alarm** — খুবই লাইটওয়েট রিমাইন্ডার অ্যাপ। Windows + Android — দুটোতেই চলে, একই ধারণা।

- একাধিক অ্যালার্ম: প্রতিটার নিজের লেখা, নিজের সময় (মিনিটে, ১–১৪৪০), নিজের রং
- সময় হলে স্ক্রিনের উপর ৫০% ট্রান্সপারেন্ট রঙের ওভারলে + তার উপর বড় করে লেখা
- মৃদু বিপ: ২ বার ছোট আওয়াজ
- যেকোনো মাউস মুভমেন্ট / ক্লিক / টাচ করলেই ওভারলে চলে যাবে
- অ্যাপের ভিতর থেকে বন্ধ না করা পর্যন্ত নির্দিষ্ট সময় পরপর আবার আসবে

### Windows (ডেস্কটপ)
শুধু Python stdlib (tkinter) দিয়ে বানানো, কোনো pip প্যাকেজ লাগে না, ইন্টারনেট লাগে না।
সাউন্ড: `winsound.Beep(880 Hz, 180 ms)` x ২।

### সাউন্ড টগল v1.5.6 — বিপ সাউন্ড অন/অফ
- সেটিংস পেইজে "🔔 অ্যালার্মে বিপ সাউন্ড হবে" টগল — বন্ধ করলে ওভারলে আসবে নীরবে (লেখা + রং ঠিক থাকবে, শুধু বিপ বাজবে না)। ডিফল্ট চালু।
- Windows: চেকবক্স, `settings.json`-এ `sound_on`; `show_overlay()`-এ `if self.sound_on: play_soft_beep()`।
- Android: `SwitchMaterial` (`switchSound`), SharedPreferences-এ `sound_on`; `ReminderService.playSoftBeep()` শুরুতেই চেক করে ফিরে যায়।

### নাম + আইকন v1.5.5 — অ্যাপের নাম ইংলিশে, নতুন আইকন
- অ্যাপের নাম এখন সব জায়গায় ইংলিশে **"Light Alarm"** — Windows উইন্ডো টাইটেল/সাইডবার/ট্রে (`APP_NAME`), Android লঞ্চার নাম (`app_name`) + হেডার (`title`) + নোটিফিকেশন। অ্যাপের ভেতরের বাকি লেখা আগের মতো বাংলাতেই আছে।
- আইকন: গাঢ় সবুজ (#124F36) গোল-চৌকো ব্যাকগ্রাউন্ডে সোনালি অ্যালার্ম ঘড়ি + ঘণ্টা। মাস্টার `icon.png` (1024, স্বচ্ছ কোনা) + `icon.ico` (16–256, ৭ সাইজ) রিপো রুটে — কমিট করা হয় (সোর্স অ্যাসেট, বিল্ড আউটপুট নয়)।
- Windows: PyInstaller `--icon icon.ico --add-data "icon.ico;."` (workflow + build_exe.bat), `root.iconbitmap(resource_path("icon.ico"))` — ফ্রোজেন exe-তে `_MEIPASS` থেকে, সোর্স থেকে চালালে স্ক্রিপ্টের পাশ থেকে। ইনস্টলারে `SetupIconFile=icon.ico`।
- Android: `mipmap-*/ic_launcher.png` (48–192) + গোল `ic_launcher_round.png` (বৃত্তে কাটা) + adaptive icon (`mipmap-anydpi-v26/ic_launcher.xml`, foreground `drawable/ic_launcher_foreground.png` 432px ক্যানভাসে 300px ডিজাইন, background `@color/ic_launcher_background` #124F36)। Manifest: `android:icon="@mipmap/ic_launcher"`, `roundIcon="@mipmap/ic_launcher_round"` (আগে ছিল সিস্টেমের `@android:drawable/ic_lock_idle_alarm`)।

### বাগফিক্স v1.5.4 — v1.5.3-র Android বিল্ড ফেইল (textColorOptions ঘোষণা হয়নি)
- v1.5.3-এ build-windows পাস করেছিল, build-android "Build APK"-তে ফেইল: `Unresolved reference: textColorOptions` (MainActivity.kt:252, 283)। কারণ: লেখার রঙের বোতাম বানানো কোড (`buildTextColorRow`) `textColorOptions` তালিকাটা ব্যবহার করে, কিন্তু তালিকাটার ঘোষণা (`private val textColorOptions = listOf(...)`) ফাইলে বসেইনি — স্ক্রিপ্টে `str.replace()` ভুল নাম (`colorOptions`, আসল নাম `presetColors`) ধরে চালানো হয়েছিল, আর replace না মিললে চুপচাপ কিছুই করে না, এররও দেয় না। এখন ঘোষণাটা `selectedTextColor`-এর পাশে যোগ করা হয়েছে।
- **শিক্ষা:** স্ক্রিপ্ট দিয়ে এডিট করলে প্রতিটা replace-এর পর grep দিয়ে যাচাই করো — replace না মিললে চুপচাপ ফেইল করে।

### লেখার রং বাছাই v1.5.3 — প্রতিটা অ্যালার্মে নিজের লেখার রং
- আগে লেখার রং অটো ছিল — ব্যাকগ্রাউন্ড দেখে সাদা/কালো নিজে বেছে নিত। এখন প্রতিটা অ্যালার্মে লেখার রং আলাদা করে বেছে নেওয়া যায়: **অটো** (আগের মতো), সাদা, কালো, সোনালি, সবুজ, নীল, লাল।
- Windows: নতুন পেইজে "লেখার রং" সারি (অটো বোতাম + রঙের চিপ) + প্রিভিউতে ওই রংই দেখায়; অ্যালার্ম কার্ডে "লেখা: সোনালি" লেখা থাকে; ওভারলে `text_color_for()` দিয়ে রং নেয়। পুরনো অ্যালার্মে `text_color` না থাকলে "auto" ধরে নেয়। অ্যালার্ম dict-এ নতুন ফিল্ড `text_color`।
- Android: `Reminder.textColor` (ডিফল্ট "auto"), JSON-এ সেভ হয়; নতুন পেইজে `textColorRow` + `buildTextColorRow()`/`markSelectedTextColor()`; সার্ভিসে `EXTRA_TEXT_COLOR` দিয়ে ওভারলেতে পাঠায়, কিউতে `Triple(text, color, textColor)`; `ReminderStore.textColorFor()` + `textColorName()`।
- সাবধান: ওভারলেতে রং আর লেখার রং কাছাকাছি হলে লেখা পড়া যাবে না (যেমন সবুজ ব্যাকগ্রাউন্ডে সবুজ লেখা) — তাই "অটো" ডিফল্ট রাখা হয়েছে।

### রিমোট কনফিগ v1.5.2 — ওয়েবসাইটের মতো ডাটা আপডেট
- রিপোর `remote-config.json` ফাইলটাই "সার্ভার" — ওটা বদলালেই পরের বার অ্যাপ খুললে নতুন ডাটা চলে আসবে, কোনো ইনস্টল লাগবে না। এখন এতে আছে: `announcement` + `announcement_id` (হোম পেইজে সোনালি কার্ডে দেখায়, "ঠিক আছে" চাপলে আর দেখাবে না — Windows-এ `settings.json`-এ `dismissed_announcement`, Android-এ SharedPreferences-এ) আর `update_check_hours` (অটো-আপডেট চেক কত ঘণ্টা পরপর)।
- Windows: `fetch_remote_config()` অ্যাপ খোলার ৩ সেকেন্ড পর চলে (ব্যাকগ্রাউন্ড থ্রেড), `%APPDATA%\LightAlarm\remote-config.json`-এ cache রাখে — ইন্টারনেট না থাকলে cache-ই দেখায়।
- Android: `fetchRemoteConfig()` onCreate-এ চলে, cache SharedPreferences-এ (`remote_config_json`)।
- সত্যিটা: ডাটা/কনটেন্ট এভাবেই ওয়েবসাইটের মতো আপডেট হয়। কিন্তু কোড/ফিচার/বাগফিক্স কখনো এভাবে আসতে পারে না — নেটিভ অ্যাপের কোড ডিভাইসে থাকে, তাই নতুন কোডের জন্য নতুন binary লাগবেই। সেটার জন্য v1.5.1-এর অটো-আপডেটার আছে (এক ট্যাপ + ২ সেকেন্ডের রিস্টার্ট) — নেটিভ অ্যাপে এর চেয়ে বেশি ওয়েবসাইটের মতো করা যায় না।

### অটো-আপডেট v1.5.0 — আর ইনস্টল করতে হবে না
- **Windows:** অ্যাপ নিজেই GitHub Releases API দেখে — খোলার ৫ সেকেন্ড পর, তারপর প্রতি ৬ ঘণ্টায় (অটো আপডেট চালু থাকলে, ডিফল্ট চালু)। নতুন ভার্সন থাকলে `LightAlarm.exe` ডাউনলোড করে, একবার জিজ্ঞেস করে ("এখনই আপডেট করে আবার চালু করব?"), তারপর ছোট `update.bat` দিয়ে নিজের exe বদলে আবার চালু হয়। `.bat` অ্যাপ বন্ধের জন্য ২ সেকেন্ড অপেক্ষা করে, exe কপি করে; Program Files-এ লিখতে না পারলে PowerShell `Start-Process -Verb RunAs` দিয়ে একবার অ্যাডমিন (UAC) চায়, তারপর আবার কপি করে। অ্যালার্ম/ইতিহাস `%APPDATA%`-তে থাকে, তাই আপডেটে কিছু মুছে না। সেটিংস পেইজে অটো-আপডেট চেকবক্স (`settings.json`-এ `auto_update`) + "আপডেট চেক করুন" বোতাম (ম্যানুয়াল)। সোর্স থেকে চালালে (frozen নয়) শুধু জানাবে, বদলাবে না।
- **Android:** অ্যাপ নিজেই Releases API দেখে (খুললে, সুইচ চালু থাকলে — SharedPreferences `auto_update`, ডিফল্ট চালু) + সেটিংসের "আপডেট চেক করুন" বোতাম। নতুন APK থাকলে ডায়ালগ → ডাউনলোড (cache-এ) → FileProvider দিয়ে ইনস্টল প্রম্পট খোলে — এক ট্যাপে "ইনস্টল" চাপলেই আপডেট। Android সাইডলোড করা অ্যাপ চুপচাপ আপডেট করতে দেয় না, তাই একটা ট্যাপ লাগবেই। `INTERNET` অনুমতি + FileProvider (`@xml/file_paths`, cache-path) যোগ করা হয়েছে।
- **Android সাইনিং (খুব জরুরি):** একই সাইনিং কি না থাকলে পুরনো APK-র উপরে আপডেট বসে না — "App not installed" হয়, আনইনস্টল করে আবার ইনস্টল করতে হয় (অ্যালার্ম মুছে যায়)। তাই রিলিজ কি বানানো হয়েছে (PKCS#12, alias `lightalarm`, ২৫ বছর) — ফাইল Pip-এর মেশিনে `~/workspace/lightalarm-keystore/`-এ, রিপোতে নেই, কখনো কমিট করবে না। GitHub Secrets-এ ৪টা Secret লাগে: `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD` — মানগুলো `github-secrets.md` ফাইলে (একই ফোল্ডারে)। Secret থাকলে workflow `assembleRelease` (সাইন করা APK) বানায়, না থাকলে আগের মতো `assembleDebug`। কি হারিয়ে গেলে আর আপডেট পথ থাকবে না — ব্যাকআপ যত্নে রাখতে হবে।

### বাগফিক্স v1.4.1 — বাংলা ভাঙা (Windows) + বাটনে ক্র্যাশ (Android)
- **Windows বাংলা:** Tk-এর ফন্ট খোঁজা (`tkfont.families()`) ফ্রোজেন অ্যাপে সবসময় "Nirmala UI" খুঁজে পেত না, তখন ফলব্যাক ফন্ট হতো Segoe UI — যাতে বাংলা অক্ষরই নেই, তাই যুক্তাক্ষর ভেঙে আলাদা দেখাত। এখন Windows-এ সরাসরি "Nirmala UI" ব্যবহার করা হয় (Windows 10/11-এ বিল্ট-ইন), আর পুরো অ্যাপের ডিফল্ট ফন্ট `root.option_add("*Font", ...)` দিয়ে বাংলা-সক্ষম ফন্টে সেট করা থাকে। লম্বা বাংলা লেখা কার্ডে এখন ভাঁজ (wraplength) হয়, কেটে যায় না।
### বাগফিক্স v1.5.2 — Android Build APK ফেইল (v1.5.1)
- v1.5.1-এ build-windows পাস করেছিল, build-android "Build APK" ধাপে ফেইল — কারণ `versionTuple(latest) <= versionTuple(current)`। Kotlin-এ `List` Comparable নয়, তাই `<=` কম্পাইলই হয় না। এখন `isNewerVersion()` সংখ্যা ধরে ধরে তুলনা করে। মনে রাখো: Kotlin-এ List-এ `<`/`<=`/`>` চলে না।

- **Android ক্র্যাশ:** MainActivity ছিল সাধারণ `Activity` — Material কম্পোনেন্টের (MaterialButton, TextInputLayout, BottomNavigationView, SwitchMaterial) আসল হোস্ট `AppCompatActivity`, তাই বাটনে ক্র্যাশ করত। এখন `AppCompatActivity` + `androidx.appcompat:appcompat:1.7.0`। সাথে: সার্ভিস চালু `startServiceSafe()` দিয়ে — ব্যর্থ হলে টোস্ট দেখাবে, ক্র্যাশ করবে না; `ReminderService.onCreate()`-এ `startForeground` টাইপ স্পষ্ট করে (`FOREGROUND_SERVICE_TYPE_SPECIAL_USE`) — Android 14-এ টাইপ না মিললে চালুর সময়েই ক্র্যাশ হতো; BottomNavigationView-এ প্রোগ্রাম্যাটিক সিলেকশন আর লিসেনারকে আলাদা করা (navProgrammatic গার্ড); BootReceiver-এ সার্ভিস চালু try-catch-এ মোড়ানো।

### UI v1.4.0 — মাল্টি-পেইজ, প্রতি পেইজে কম অ্যাকশন (Windows + Android)
- **নিয়ম:** প্রতি পেইজে যত কম অ্যাকশন দেওয়া যায় — প্রয়োজনে অনেক পেইজ থাকবে। এক পেইজে সবকিছু গাদাগাদি করে দেওয়া যাবে না।
- **Windows:** বাম সাইডবার নেভিগেশন — হোম / অ্যালার্ম / নতুন / ইতিহাস / সেটিংস, একবারে একটা পেইজ। হোমে শুধু পরের অ্যালার্মের কাউন্টডাউন + ২টা বোতাম; অ্যালার্ম পেইজে শুধু তালিকা; নতুন পেইজে শুধু ফর্ম; ইতিহাস পেইজে শুধু তালিকা + মুছুন; সেটিংস পেইজে থিম, স্টার্টআপ, আপডেট, বের হওয়া।
- **Android:** নিচে BottomNavigationView — হোম / অ্যালার্ম / নতুন / ইতিহাস / সেটিংস, একই পেইজ ভাগ। ইতিহাস পেইজ নতুন — `HistoryStore` (SharedPreferences) + সার্ভিস বাজলেই লগ করে।
- **অ্যাডমিন আপডেট (Windows):** ইনস্টলারে `PrivilegesRequired=admin` (UAC) + `AppMutex=LightAlarmAppMutex` + `CloseApplications=yes` — আপডেটের সময় চলমান অ্যাপ বন্ধ করতে বলবে, Program Files ওভাররাইট করতে পারবে। অ্যাপ চালু হতেই `CreateMutexW("LightAlarmAppMutex")` বানায়। সেটিংস পেইজের "আপডেট চেক করুন" GitHub Releases API দেখে, নতুন ভার্সন থাকলে ইনস্টলার ডাউনলোড করে `ShellExecuteW runas` (অ্যাডমিন) দিয়ে চালায়, তারপর অ্যাপ নিজে বন্ধ হয়। Android-এ আপডেট বোতাম Releases পেইজ খুলে দেয়।

### UI রিডিজাইন v1.3.0 — মডার্ন (Windows + Android দুটোতেই)
- **প্যালেট:** সাইটের সবুজ-সোনালি — প্রাইমারি `#0E7C5B`, সোনালি `#C9A227`, ব্যাকগ্রাউন্ড `#F2F7F1` (লাইট) / `#121613` (ডার্ক)।
- **Windows:** কাস্টম tkinter UI — সবুজ হেডার ব্যানার + সোনালি লাইন, সাদা কার্ডে নতুন অ্যালার্ম, প্রতিটা অ্যালার্ম নিজের কার্ডে (রঙের স্ট্রিপ + স্ট্যাটাস পিল + চালু/বন্ধ, এখনই দেখান, মুছুন বোতাম), স্ক্রল করা যায়, ডার্ক / লাইট টগল বোতাম (🌙/☀️, `settings.json`-এ সেভ থাকে)। Treeview আর ব্যবহার করা হয় না — পুরনো দেখাত।
- **Android:** Material 3 (DayNight) — `com.google.android.material:material:1.12.0`, `Theme.Material3.DayNight.NoActionBar`, ফোনের ডার্ক মোড অনুযায়ী নিজে বদলায়। হেডার MaterialCardView, নতুন অ্যালার্ম কার্ডে TextInputLayout, রঙের MaterialButton চিপ, অ্যালার্ম কার্ডে SwitchMaterial টগল, `values-night/colors.xml`-এ ডার্ক রং।

### Windows v1.2.0 — ইনস্টলার, ট্রে, ইতিহাস
- **ইনস্টলার:** Inno Setup (`installer.iss`) — `LightAlarm-Setup.exe`। `C:\Program Files\Light Alarm`-এ ইনস্টল হয়, Start Menu / Desktop শর্টকাট, ঐচ্ছিক স্টার্টআপ টাস্ক।
- **ডেটা কোথায়:** `%APPDATA%\LightAlarm\alarms.json` + `history.json`। ইনস্টলার / আনইনস্টলার ওই ফোল্ডার ছোঁয় না — আপডেট / রি-ইনস্টল করলেও অ্যালার্ম ও ইতিহাস থেকে যায়। পুরনো ভার্সনের স্ক্রিপ্টের পাশের `alarms.json` একবার অটো মাইগ্রেট হয়।
- **ইতিহাস:** প্রতিবার অ্যালার্ম বাজলে সময় + লেখা + মিনিট `history.json`-এ লেখা হয় (সর্বশেষ ২০০টা), অ্যাপে "ইতিহাস" অংশে দেখা যায়, মুছা যায়।
- **ট্রে:** `pystray` + Pillow দিয়ে সিস্টেম ট্রে আইকন। X চাপলে অ্যাপ বন্ধ হয় না — ট্রে-তে লুকিয়ে যায়, ব্যাকগ্রাউন্ডে চলতেই থাকে। ট্রে মেনু: দেখান / সব চালু / সব বন্ধ / বের হোন। pystray না থাকলে ট্রে ছাড়াই চলে, X চাপলে মিনিমাইজ হয়।
- **স্টার্টআপ:** অ্যাপের চেকবক্স বা ইনস্টলারের স্টার্টআপ টাস্ক — Registry `HKCU\...\Run\LightAlarm`-এ লেখে।

### Android (ফোন)
নেটিভ Kotlin অ্যাপ, `android/` ফোল্ডারে। লাইব্রেরি: androidx.core + Material 3 (`com.google.android.material:material:1.12.0`)।
- ফোরগ্রাউন্ড সার্ভিস (`ReminderService`) প্রতি সেকেন্ডে চেক করে, সময় হলে ওভারলে দেখায়
- ওভারলে: `WindowManager` + `TYPE_APPLICATION_OVERLAY`, ব্যাকগ্রাউন্ড View-এ `alpha = 0.5f`, তার উপর ১০০% অস্বচ্ছ বড় লেখা
- সাউন্ড: `ToneGenerator` (STREAM_ALARM, ভলিউম ২৫/১০০), ১৮০ ms x ২
- অ্যালার্মগুলো SharedPreferences-এ JSON হিসেবে সেভ থাকে
- ফোন রিস্টার্ট হলে চালু অ্যালার্ম থাকলে সার্ভিস আবার চালু হয় (`BootReceiver`)
- দুটো অনুমতি লাগবেই: **অন্য অ্যাপের উপরে দেখান** (SYSTEM_ALERT_WINDOW) আর **ব্যাটারি অপটিমাইজেশন থেকে বাদ** — না হলে সময়মতো বাজবে না

## স্থায়ী নিয়ম (Standing rules)

1. **সব মডিফিকেশন এখানেই পুশ করতে হবে** — `git@github.com:muhammadmahdi0/reminder-app.git`, `main` ব্রাঞ্চ। অন্য কোথাও নয়।
2. **প্রতি কমিটের আগে AGENTS.md ও README.md — দুটোই আপডেট করতে হবে।** ফিচার বদলালে README-এর ফিচার/ব্যবহার অংশ, আর নিয়ম/বিল্ড/রিলিজ বদলালে AGENTS.md — দুটোতেই লিখতে হবে। কোনো পারমিশন চাইতে হবে না, সরাসরি পুশ।
3. **exe / ইনস্টলার / APK কখনো রিপোতে কমিট করা যাবে না।** `LightAlarm.exe`, `LightAlarm-Setup.exe` ও `LightAlarm.apk` `.gitignore`-এ আছে। সবই শুধু GitHub **Release**-এ যাবে (নিচে দেখুন)।
4. Windows + Android — দুটোই সমান গুরুত্বপূর্ণ। একটায় ফিচার বদলালে অন্যটায়ও একই ফিচার আনার চেষ্টা করো।

## ফাইল

- `alarm.py` — Windows মূল অ্যাপ (একটাই ফাইল)
- `android/` — Android অ্যাপ (Kotlin, Gradle)
  - `android/app/src/main/java/com/lightalarm/app/MainActivity.kt` — মূল স্ক্রিন
  - `android/app/src/main/java/com/lightalarm/app/ReminderService.kt` — ফোরগ্রাউন্ড সার্ভিস + ওভারলে + বিপ
  - `android/app/src/main/java/com/lightalarm/app/Reminder.kt` — ডেটা + SharedPreferences স্টোরেজ
  - `android/app/src/main/java/com/lightalarm/app/BootReceiver.kt` — রিস্টার্টের পর সার্ভিস চালু
  - `android/app/src/main/AndroidManifest.xml` — অনুমতি + সার্ভিস + রিসিভার
- `README.md` — ব্যবহারকারীর জন্য নিয়ম
- `AGENTS.md` — এই ফাইল, এজেন্টের জন্য নিয়ম
- `run.bat` — Windows-এ Python দিয়ে চালানো
- `build_exe.bat` — লোকাল মেশিনে exe + ইনস্টলার বানানো
- `installer.iss` — Inno Setup ইনস্টলার স্ক্রিপ্ট (LightAlarm-Setup.exe)
- `.github/workflows/build-release.yml` — ট্যাগ পুশ করলে Windows exe + ইনস্টলার + Android APK বানিয়ে একই Release-এ দেয়
- `%APPDATA%\LightAlarm\alarms.json` + `history.json` — ব্যবহারকারীর অ্যালার্ম ও ইতিহাস (অটো তৈরি হয়, রিপোতে ওঠে না)

## লোকালে চালানো / বিল্ড

```bat
:: Windows চালানো (Python লাগবে, PATH-এ টিক দিয়ে ইনস্টল করা)
run.bat
:: অথবা
python alarm.py

:: Windows exe + ইনস্টলার বানানো (লোকালে, Inno Setup থাকলে)
pip install pyinstaller pystray pillow
build_exe.bat
:: dist\LightAlarm.exe + dist-installer\LightAlarm-Setup.exe তৈরি হবে
```

```bash
# Android APK বানানো (Android Studio বা কমান্ড লাইন, JDK 17)
cd android
gradle assembleDebug
# android/app/build/outputs/apk/debug/app-debug.apk তৈরি হবে
```

## রিলিজ (exe + ইনস্টলার + APK) — এটাই অফিসিয়াল পথ

Pip-এর মেশিন Linux, তাই এখানে Windows exe বানানো যায় না। exe + ইনস্টলার + APK বানায় GitHub Actions:

1. কোড বদলে কমিট + `main`-এ পুশ করো।
2. ভার্সন ট্যাগ দাও, যেমন `v1.5.6` — ছোট ফিক্স হলে প্যাচ বাড়াও (`v1.5.7`)। Windows আর Android-এর ভার্সন একসাথেই বাড়ে।
   ```bash
   git tag v1.5.6
   git push origin v1.5.6
   ```
3. `.github/workflows/build-release.yml` চলবে — তিনটা জব:
   - `build-windows`: Python 3.12 + PyInstaller (pystray + Pillow সহ) দিয়ে `LightAlarm.exe`, তারপর Inno Setup (choco) দিয়ে `LightAlarm-Setup.exe`
   - `build-android`: JDK 17 + Android SDK + Gradle দিয়ে `LightAlarm.apk` (debug APK, সাইন করা নয় — সরাসরি ইনস্টল করা যায়)
   - `release`: তিনটা ফাইলই ঐ ট্যাগের **Release**-এ আপলোড করে
4. Actions ট্যাবে তিনটা জবেই সবুজ টিক দেখে নাও, তারপর Releases থেকে ডাউনলোড লিংক দাও:
   - ইনস্টলার: `https://github.com/muhammadmahdi0/reminder-app/releases/latest/download/LightAlarm-Setup.exe`
   - exe: `https://github.com/muhammadmahdi0/reminder-app/releases/latest/download/LightAlarm.exe`
   - APK: `https://github.com/muhammadmahdi0/reminder-app/releases/latest/download/LightAlarm.apk`
5. হাতে চালাতে চাইলে: Actions ট্যাব → Build and Release → Run workflow (তবে এতে Release তৈরি হয় না, শুধু বিল্ড চেক হয় — Release চাইলে ট্যাগই দিতে হবে)।

## Windows-এ ওভারলে কীভাবে কাজ করে

- দুইটা আলাদা ফুলস্ক্রিন উইন্ডো: নিচেরটা রং, `-alpha 0.5` (৫০% ট্রান্সপারেন্ট); উপরেরটা স্বচ্ছ (`-transparentcolor`), তাতে ১০০% অস্বচ্ছ বড় লেখা।
- গাঢ় রঙে সাদা লেখা, হালকা রঙে কালো লেখা — `contrast_text_color()` নিজে বেছে নেয়।
- বাংলা ফন্ট: সিস্টেমে যেটা আছে — Windows-এ Nirmala UI, Linux-এ Noto Sans Bengali।

## ভুল যাতে না হয়

- **Android SDK সেটআপে `android-actions/setup-android` ব্যবহার কোরো না।** v1.1.0-তে (2026-12-09) ঐ ধাপেই বিল্ড ফেইল করেছিল — Windows জব পাস করেছিল, Android জব ১৭ সেকেন্ডে "Set up Android SDK"-তে ফেইল, release জব চলেইনি। ubuntu রানারে Android SDK আগেই থাকে (`ANDROID_HOME`), তাই শুধু JDK 17 + Gradle দিয়েই বিল্ড করতে হবে। v1.1.1-এ ঐ ধাপ তুলে দিয়ে, checkout/setup-java v5 আর setup-gradle v4-এ আপগ্রেড করে ঠিক করা হয়েছে।
- exe / APK রিপোতে কমিট কোরো না — Release-এ যাবে।
- ট্যাগ ছাড়া শুধু `main` পুশ করলে বিল্ড হয় না — Release চাইলে ট্যাগ দিতেই হবে।
- Android-এ নতুন অনুমতি লাগলে Manifest + MainActivity-এর অনুমতি বোতাম — দুটোতেই যোগ করো।
- **workflow-এর `if:`-এ `secrets` ব্যবহার কোরো না।** v1.5.0-তে (2026-12-09) `if: secrets.KEYSTORE_BASE64 != ''` দেওয়ায় GitHub পুরো workflow ফাইল reject করেছিল ("Unrecognized named-value: 'secrets'") — কোনো জবই চলেনি, Release খালি ছিল। Secret-এর গার্ড সবসময় bash-এর ভেতরে দাও, ধাপটা সবসময় চালাও।
- নতুন ফিচার দিলে README-এর "যা যা করে" অংশটাও আপডেট কোরো, Windows + Android দুই অংশেই।
