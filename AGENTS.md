# AGENTS.md — reminder-app

এই রিপোর অপারেটিং ম্যানুয়াল। Pip (এজেন্ট) এবং মানুষ — দুজনের জন্যই।

## অ্যাপটা কী

**Light Alarm (হালকা অ্যালার্ম)** — খুবই লাইটওয়েট রিমাইন্ডার অ্যাপ। Windows + Android — দুটোতেই চলে, একই ধারণা।

- একাধিক অ্যালার্ম: প্রতিটার নিজের লেখা, নিজের সময় (মিনিটে, ১–১৪৪০), নিজের রং
- সময় হলে স্ক্রিনের উপর ৫০% ট্রান্সপারেন্ট রঙের ওভারলে + তার উপর বড় করে লেখা
- মৃদু বিপ: ২ বার ছোট আওয়াজ
- যেকোনো মাউস মুভমেন্ট / ক্লিক / টাচ করলেই ওভারলে চলে যাবে
- অ্যাপের ভিতর থেকে বন্ধ না করা পর্যন্ত নির্দিষ্ট সময় পরপর আবার আসবে

### Windows (ডেস্কটপ)
শুধু Python stdlib (tkinter) দিয়ে বানানো, কোনো pip প্যাকেজ লাগে না, ইন্টারনেট লাগে না।
সাউন্ড: `winsound.Beep(880 Hz, 180 ms)` x ২। অ্যালার্মগুলো `alarms.json`-এ সেভ থাকে।

### Android (ফোন)
নেটিভ Kotlin অ্যাপ, `android/` ফোল্ডারে। কোনো বাড়তি লাইব্রেরি নেই (শুধু androidx.core)।
- ফোরগ্রাউন্ড সার্ভিস (`ReminderService`) প্রতি সেকেন্ডে চেক করে, সময় হলে ওভারলে দেখায়
- ওভারলে: `WindowManager` + `TYPE_APPLICATION_OVERLAY`, ব্যাকগ্রাউন্ড View-এ `alpha = 0.5f`, তার উপর ১০০% অস্বচ্ছ বড় লেখা
- সাউন্ড: `ToneGenerator` (STREAM_ALARM, ভলিউম ২৫/১০০), ১৮০ ms x ২
- অ্যালার্মগুলো SharedPreferences-এ JSON হিসেবে সেভ থাকে
- ফোন রিস্টার্ট হলে চালু অ্যালার্ম থাকলে সার্ভিস আবার চালু হয় (`BootReceiver`)
- দুটো অনুমতি লাগবেই: **অন্য অ্যাপের উপরে দেখান** (SYSTEM_ALERT_WINDOW) আর **ব্যাটারি অপটিমাইজেশন থেকে বাদ** — না হলে সময়মতো বাজবে না

## স্থায়ী নিয়ম (Standing rules)

1. **সব মডিফিকেশন এখানেই পুশ করতে হবে** — `git@github.com:muhammadmahdi0/reminder-app.git`, `main` ব্রাঞ্চ। অন্য কোথাও নয়।
2. **প্রতি কমিটের আগে AGENTS.md ও README.md — দুটোই আপডেট করতে হবে।** ফিচার বদলালে README-এর ফিচার/ব্যবহার অংশ, আর নিয়ম/বিল্ড/রিলিজ বদলালে AGENTS.md — দুটোতেই লিখতে হবে। কোনো পারমিশন চাইতে হবে না, সরাসরি পুশ।
3. **exe / APK কখনো রিপোতে কমিট করা যাবে না।** `LightAlarm.exe` ও `LightAlarm.apk` `.gitignore`-এ আছে। দুটোই শুধু GitHub **Release**-এ যাবে (নিচে দেখুন)।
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
- `build_exe.bat` — লোকাল মেশিনে exe বানানো
- `.github/workflows/build-release.yml` — ট্যাগ পুশ করলে Windows exe + Android APK বানিয়ে একই Release-এ দেয়
- `alarms.json` — ব্যবহারকারীর অ্যালার্ম (অটো তৈরি হয়, রিপোতে ওঠে না)

## লোকালে চালানো / বিল্ড

```bat
:: Windows চালানো (Python লাগবে, PATH-এ টিক দিয়ে ইনস্টল করা)
run.bat
:: অথবা
python alarm.py

:: Windows exe বানানো (লোকালে)
pip install pyinstaller
build_exe.bat
:: dist\LightAlarm.exe তৈরি হবে
```

```bash
# Android APK বানানো (Android Studio বা কমান্ড লাইন, JDK 17)
cd android
gradle assembleDebug
# android/app/build/outputs/apk/debug/app-debug.apk তৈরি হবে
```

## রিলিজ (exe + APK) — এটাই অফিসিয়াল পথ

Pip-এর মেশিন Linux, তাই এখানে Windows exe বানানো যায় না। exe + APK দুটোই বানায় GitHub Actions:

1. কোড বদলে কমিট + `main`-এ পুশ করো।
2. ভার্সন ট্যাগ দাও, যেমন `v1.1.0` — ছোট ফিক্স হলে প্যাচ বাড়াও (`v1.1.1`)। Windows আর Android-এর ভার্সন একসাথেই বাড়ে।
   ```bash
   git tag v1.1.0
   git push origin v1.1.0
   ```
3. `.github/workflows/build-release.yml` চলবে — তিনটা জব:
   - `build-windows`: Python 3.12 + PyInstaller দিয়ে `LightAlarm.exe`
   - `build-android`: JDK 17 + Android SDK + Gradle দিয়ে `LightAlarm.apk` (debug APK, সাইন করা নয় — সরাসরি ইনস্টল করা যায়)
   - `release`: দুটো ফাইলই ঐ ট্যাগের **Release**-এ আপলোড করে
4. Actions ট্যাবে তিনটা জবেই সবুজ টিক দেখে নাও, তারপর Releases থেকে ডাউনলোড লিংক দাও:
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
- নতুন ফিচার দিলে README-এর "যা যা করে" অংশটাও আপডেট কোরো, Windows + Android দুই অংশেই।
