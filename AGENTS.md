# AGENTS.md — reminder-app

এই রিপোর অপারেটিং ম্যানুয়াল। Pip (এজেন্ট) এবং মানুষ — দুজনের জন্যই।

## অ্যাপটা কী

**Light Alarm (হালকা অ্যালার্ম)** — খুবই লাইটওয়েট ডেস্কটপ রিমাইন্ডার অ্যাপ।
শুধু Python stdlib (tkinter) দিয়ে বানানো, কোনো pip প্যাকেজ লাগে না, ইন্টারনেট লাগে না।

- একাধিক অ্যালার্ম: প্রতিটার নিজের লেখা, নিজের সময় (মিনিটে, ১–১৪৪০), নিজের রং
- সময় হলে স্ক্রিনের উপর ৫০% ট্রান্সপারেন্ট রঙের ওভারলে + তার উপর বড় করে লেখা
- মৃদু বিপ: ২ বার ছোট আওয়াজ (Windows-এ `winsound.Beep(880 Hz, 180 ms)`)
- যেকোনো মাউস মুভমেন্ট / ক্লিক / কি চাপলেই ওভারলে চলে যাবে
- অ্যাপের ভিতর থেকে বন্ধ না করা পর্যন্ত নির্দিষ্ট সময় পরপর আবার আসবে
- অ্যালার্মগুলো `alarms.json`-এ সেভ থাকে

## স্থায়ী নিয়ম (Standing rules)

1. **সব মডিফিকেশন এখানেই পুশ করতে হবে** — `git@github.com:muhammadmahdi0/reminder-app.git`, `main` ব্রাঞ্চ। অন্য কোথাও নয়।
2. **প্রতি কমিটের আগে AGENTS.md ও README.md — দুটোই আপডেট করতে হবে।** ফিচার বদলালে README-এর ফিচার/ব্যবহার অংশ, আর নিয়ম/বিল্ড/রিলিজ বদলালে AGENTS.md — দুটোতেই লিখতে হবে। কোনো পারমিশন চাইতে হবে না, সরাসরি পুশ।
3. **exe কখনো রিপোতে কমিট করা যাবে না।** `LightAlarm.exe` `.gitignore`-এ আছে। exe শুধু GitHub **Release**-এ যাবে (নিচে দেখুন)।
4. Windows-ই মূল টার্গেট। Mac/Linux-এ `python3 alarm.py` চললেই হবে, আলাদা বিল্ড লাগে না।

## ফাইল

- `alarm.py` — মূল অ্যাপ (একটাই ফাইল)
- `README.md` — ব্যবহারকারীর জন্য নিয়ম
- `AGENTS.md` — এই ফাইল, এজেন্টের জন্য নিয়ম
- `run.bat` — Windows-এ Python দিয়ে চালানো
- `build_exe.bat` — লোকাল মেশিনে exe বানানো
- `.github/workflows/build-release.yml` — ট্যাগ পুশ করলে Windows exe বানিয়ে Release করে
- `alarms.json` — ব্যবহারকারীর অ্যালার্ম (অটো তৈরি হয়, রিপোতে ওঠে না)

## লোকালে চালানো / বিল্ড

```bat
:: চালানো (Python লাগবে, PATH-এ টিক দিয়ে ইনস্টল করা)
run.bat
:: অথবা
python alarm.py

:: exe বানানো (লোকালে)
pip install pyinstaller
build_exe.bat
:: dist\LightAlarm.exe তৈরি হবে
```

## রিলিজ (exe) — এটাই অফিসিয়াল পথ

Pip-এর মেশিন Linux, তাই এখানে Windows exe বানানো যায় না। exe বানায় GitHub Actions-এর Windows রানার:

1. কোড বদলে কমিট + `main`-এ পুশ করো।
2. ভার্সন ট্যাগ দাও, যেমন `v1.0.0`, `v1.1.0` — ছোট ফিক্স হলে প্যাচ বাড়াও (`v1.0.1`)।
   ```bash
   git tag v1.0.0
   git push origin v1.0.0
   ```
3. `.github/workflows/build-release.yml` চলবে: Python 3.12 + PyInstaller দিয়ে `LightAlarm.exe` বানিয়ে ঐ ট্যাগের **Release**-এ আপলোড করবে।
4. Actions ট্যাবে সবুজ টিক দেখে নাও, তারপর Releases থেকে ডাউনলোড লিংক দাও:
   `https://github.com/muhammadmahdi0/reminder-app/releases/latest/download/LightAlarm.exe`
5. হাতে চালাতে চাইলে: Actions ট্যাব → Build Windows exe and Release → Run workflow (তবে এতে Release তৈরি হয় না, শুধু বিল্ড চেক হয় — Release চাইলে ট্যাগই দিতে হবে)।

## Windows-এ ওভারলে কীভাবে কাজ করে

- দুইটা আলাদা ফুলস্ক্রিন উইন্ডো: নিচেরটা রং, `-alpha 0.5` (৫০% ট্রান্সপারেন্ট); উপরেরটা স্বচ্ছ (`-transparentcolor`), তাতে ১০০% অস্বচ্ছ বড় লেখা।
- গাঢ় রঙে সাদা লেখা, হালকা রঙে কালো লেখা — `contrast_text_color()` নিজে বেছে নেয়।
- বাংলা ফন্ট: সিস্টেমে যেটা আছে — Windows-এ Nirmala UI, Linux-এ Noto Sans Bengali।

## ভুল যাতে না হয়

- exe রিপোতে কমিট কোরো না — Release-এ যাবে।
- ট্যাগ ছাড়া শুধু `main` পুশ করলে exe বানানো হয় না — Release চাইলে ট্যাগ দিতেই হবে।
- নতুন ফিচার দিলে README-এর "যা যা করে" অংশটাও আপডেট কোরো।
