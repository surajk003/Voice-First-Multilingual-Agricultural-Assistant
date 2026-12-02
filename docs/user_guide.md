# User guide: for farmers, shop owners and extension workers

> The sample replies below come from the **demo setup with placeholder content**. They show how the assistant behaves, not
> verified farming advice. Translations were written by the developer and need native-speaker review.

## How to use it

1. Send a **voice note** (or text) to the assistant's WhatsApp number. Speak slowly, in a quiet place, one question at a time.
2. The first time, it asks for your consent (reply **हां** / **होय** / **YES**). Your voice note is used only to answer you and is
   deleted after the retention period.
3. You get a **short voice reply** (under 30 seconds) and a **text copy**. The reply names its **source**.
4. Tap 👍 or 👎 under the answer. A 👎 sends your question to an expert for review.

## What it can help with

* **Crop advice and pests**: yellow leaves, sowing, pests such as pink bollworm.
* **Government schemes**: for example PM-KISAN.
* **Mandi prices**: say the crop and the market ("गेहूं का भाव पुणे मंडी में"). The reply says **"data as of"** the date.
* **Weather**: say the place ("पुण्यात हवामान कसे आहे?").

## What it will *not* do

It will not guess. If it is not sure it says so and points you to the **Kisan Call Centre 1800-180-1551** or your **local KVK**.
For **pesticide quantities** it answers only from an expert-approved source and always adds a safety note; otherwise it refuses.
It does not apply for schemes, handle money, or diagnose plant photos (not in version 1).

## Example conversations

**Marathi, crop advice**

> 🎤 "माझ्या कापसाची पाने पिवळी पडत आहेत, काय करावे?"
> 🔊 "कापसाची पाने पिवळी पडण्याची अनेक कारणे असू शकतात, जसे की अन्नद्रव्यांची कमतरता, पाणी कमी किंवा जास्त होणे, आणि रस शोषणारे किडे. … स्रोत: <स्रोताचे नाव>."

**Hindi, not sure -> refers you**

> 🎤 "सोयाबीन में खाद कब डालें?"
> 🔊 "मुझे इसका पक्का जवाब नहीं पता, इसलिए मैं अंदाज़ा नहीं लगाऊंगा। कृपया किसान कॉल सेंटर 1800-180-1551 पर फोन करें या अपने नज़दीकी केवीके से संपर्क करें।"

**Hindi, price**

> 🎤 "पुणे मंडी में गेहूं का भाव आज क्या है?"
> 🔊 "गेहूं, पुणे मंडी: औसत भाव … रुपये प्रति क्विंटल, न्यूनतम …, अधिकतम …। डेटा <तारीख> तक का। स्रोत: …"

**Noisy recording -> asks again**

> 🔊 "मैं ठीक से सुन नहीं पाया। कृपया शांत जगह से अपना सवाल धीरे-धीरे दोबारा भेजें।"

**Missing place -> asks**

> 🎤 "मौसम कैसा है?" 🔊 "आपका खेत किस राज्य या जिले में है? …"

## Tips for better answers

* Name the **crop** and **place** ("कापूस", "नागपूर").
* Ask about **one thing** at a time.
* You may mix English crop names into Hindi/Marathi.
* This is information, not a substitute for an agronomist: confirm chemical use with your KVK or agriculture officer.

## For extension workers / admins

Use the admin console (port 8501, token required): approve or reject documents, add glossary terms (crop/pest names in both
languages), review conversations marked **needs review**, write the correct answer, and **promote** it into the evaluation set so
the same mistake is tested next time.
