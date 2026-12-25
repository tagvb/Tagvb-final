import { useState } from "react";
import { SparklesIcon } from "./Icons";

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी (Hindi)" },
  { code: "ta", label: "தமிழ் (Tamil)" },
  { code: "te", label: "తెలుగు (Telugu)" },
  { code: "kn", label: "ಕನ್ನಡ (Kannada)" },
  { code: "ml", label: "മലയാളം (Malayalam)" },
  { code: "bn", label: "বাংলা (Bengali)" },
  { code: "mr", label: "मराठी (Marathi)" },
];

const COPY = {
  en: {
    title: "Booking Help Assistant",
    subtitle: "Ask a fixed question or type keywords",
    greeting:
      "Hello! Choose a language and click any question below (or type a keyword like bundle, single, trust, cancel, vendor) to learn how booking works on TAG-VB.",
    placeholder: "Type e.g. bundle, single, trust, cancel...",
    send: "Ask",
    fallback:
      "Sorry, I only answer fixed booking help topics. Please tap one of the quick questions below.",
    faqs: [
      {
        id: "single",
        keywords: ["single", "individual", "vendor", "one"],
        q: "How to book a single vendor?",
        a: "Go to Explore Vendors, open any approved vendor, choose a service or package, enter your event date, guest count, and location, then click Request Booking.",
      },
      {
        id: "bundle",
        keywords: ["bundle", "ga", "optimize", "package", "event"],
        q: "How to book an optimized bundle?",
        a: "Go to My Events, create an event with your date, budget, guest count, and required categories. Open the event and click Fast Optimized GA (or Baseline GA), then click Book This Bundle.",
      },
      {
        id: "trust",
        keywords: ["trust", "score", "verified", "0.60"],
        q: "How does Trust Score work?",
        a: "Every vendor is scored on 6 factors (verification, quality, reliability, reviews, responsiveness, completeness). Only vendors with Trust Score >= 0.60 are eligible for GA bundles.",
      },
      {
        id: "cancel",
        keywords: ["cancel", "status", "accept", "reject", "booking"],
        q: "How do confirmations & cancellations work?",
        a: "Vendors review your request and accept or reject it. Once accepted, the date is reserved. You can track or cancel pending/active bookings from My Bookings.",
      },
    ],
  },
  hi: {
    title: "बुकिंग सहायता सहायक",
    subtitle: "नीचे दिए गए प्रश्न चुनें या शब्द लिखें",
    greeting:
      "नमस्ते! भाषा चुनें और TAG-VB पर बुकिंग के बारे में जानने के लिए नीचे किसी भी प्रश्न पर क्लिक करें।",
    placeholder: "जैसे: bundle, single, trust, cancel लिखें...",
    send: "पूछें",
    fallback:
      "क्षमा करें, मैं केवल बुकिंग से जुड़े तय प्रश्नों के उत्तर देता हूँ। कृपया नीचे दिए गए विकल्प चुनें।",
    faqs: [
      {
        id: "single",
        keywords: ["single", "individual", "vendor", "एक"],
        q: "एक वेंडर को कैसे बुक करें?",
        a: "Explore Vendors पर जाएं, किसी स्वीकृत वेंडर को चुनें, सेवा या पैकेज चुनकर तारीख, मेहमानों की संख्या और स्थान भरें, फिर Request Booking पर क्लिक करें।",
      },
      {
        id: "bundle",
        keywords: ["bundle", "ga", "optimize", "बंडल"],
        q: "ऑप्टिमाइज़्ड बंडल कैसे बुक करें?",
        a: "My Events में अपना इवेंट (तारीख, बजट, मेहमान और श्रेणियाँ) बनाएं। इवेंट खोलकर Fast Optimized GA दबाएं और फिर Book This Bundle पर क्लिक करें।",
      },
      {
        id: "trust",
        keywords: ["trust", "score", "ट्रस्ट"],
        q: "ट्रस्ट स्कोर कैसे काम करता है?",
        a: "हर वेंडर को सत्यापन, गुणवत्ता, विश्वसनीयता और समीक्षाओं के आधार पर स्कोर मिलता है। केवल 0.60 या उससे अधिक स्कोर वाले वेंडर ही बंडल में आते हैं।",
      },
      {
        id: "cancel",
        keywords: ["cancel", "status", "रद्द"],
        q: "कन्फर्मेशन और रद्दीकरण कैसे होता है?",
        a: "वेंडर आपके अनुरोध को स्वीकार या अस्वीकार करते हैं। स्वीकार होने पर तारीख आरक्षित हो जाती है। आप My Bookings से स्थिति देख या बुकिंग रद्द कर सकते हैं।",
      },
    ],
  },
  ta: {
    title: "முன்பதிவு உதவி",
    subtitle: "கீழே உள்ள கேள்வியை தேர்வு செய்யவும்",
    greeting:
      "வணக்கம்! TAG-VB-இல் முன்பதிவு செய்வது எப்படி எனத் தெரிந்துகொள்ள உங்கள் மொழியைத் தேர்ந்தெடுத்து கேள்வியை அழுத்தவும்.",
    placeholder: "bundle, single, trust, cancel என தட்டச்சு செய்க...",
    send: "கேள்",
    fallback:
      "மன்னிக்கவும், நிலையான முன்பதிவு கேள்விகளுக்கு மட்டுமே பதிலளிக்க முடியும். கீழே உள்ள கேள்விகளைத் தேர்ந்தெடுக்கவும்.",
    faqs: [
      {
        id: "single",
        keywords: ["single", "vendor", "individual"],
        q: "ஒரு வெண்டரை எப்படி முன்பதிவு செய்வது?",
        a: "Explore Vendors பக்கத்திற்குச் சென்று, ஒரு வெண்டரைத் தேர்ந்தெடுத்து, தேதி, விருந்தினர் எண்ணிக்கை மற்றும் இடத்தை உள்ளிட்டு Request Booking அழுத்தவும்.",
      },
      {
        id: "bundle",
        keywords: ["bundle", "ga", "optimize"],
        q: "ஆப்டிமைஸ் செய்யப்பட்ட பண்டில் எப்படி முன்பதிவு செய்வது?",
        a: "My Events-இல் உங்கள் நிகழ்வை (தேதி, பட்ஜெட், வகைகள்) உருவாக்கி, Fast Optimized GA அழுத்தி, பிடித்த பண்டிலில் Book This Bundle கிளிக் செய்யவும்.",
      },
      {
        id: "trust",
        keywords: ["trust", "score"],
        q: "Trust Score எப்படி செயல்படுகிறது?",
        a: "சரிபார்ப்பு, தரம், நம்பகத்தன்மை மற்றும் மதிப்பீடுகளின் அடிப்படையில் 0.60+ Trust Score கொண்ட வெண்டர்கள் மட்டுமே GA பண்டில்களில் சேர்க்கப்படுவர்.",
      },
      {
        id: "cancel",
        keywords: ["cancel", "status"],
        q: "உறுதிப்படுத்தல் & ரத்து எப்படி?",
        a: "வெண்டர் உங்கள் கோரிக்கையை ஏற்றவுடன் தேதி பதிவு செய்யப்படும். My Bookings பக்கத்தில் நிலையைப் பார்க்கலாம் அல்லது ரத்து செய்யலாம்.",
      },
    ],
  },
  te: {
    title: "బుకింగ్ సహాయం",
    subtitle: "క్రింది ప్రశ్నలలో ఒకదాన్ని ఎంచుకోండి",
    greeting:
      "నమస్కారం! TAG-VB లో బుకింగ్ ఎలా చేయాలో తెలుసుకోవడానికి మీ భాషను ఎంచుకుని క్రింది ప్రశ్నను క్లిక్ చేయండి.",
    placeholder: "bundle, single, trust, cancel అని టైప్ చేయండి...",
    send: "అడగండి",
    fallback:
      "క్షమించండి, నేను కేవలం బుకింగ్ సహాయ ప్రశ్నలకు మాత్రమే సమాధానం ఇవ్వగలను. దయచేసి క్రింది ప్రశ్నను ఎంచుకోండి.",
    faqs: [
      {
        id: "single",
        keywords: ["single", "vendor", "individual"],
        q: "ఒక వెండర్‌ను ఎలా బుక్ చేయాలి?",
        a: "Explore Vendors కు వెళ్లి, వెండర్‌ను ఎంచుకుని, తేదీ, అతిథుల సంఖ్య మరియు స్థలాన్ని నమోదు చేసి Request Booking పై క్లిక్ చేయండి.",
      },
      {
        id: "bundle",
        keywords: ["bundle", "ga", "optimize"],
        q: "ఆప్టిమైజ్ చేసిన బండిల్ ఎలా బుక్ చేయాలి?",
        a: "My Events లో మీ ఈవెంట్ (తేదీ, బడ్జెట్, కేటగిరీలు) సృష్టించి, Fast Optimized GA క్లిక్ చేసి, నచ్చిన బండిల్ పై Book This Bundle నొక్కండి.",
      },
      {
        id: "trust",
        keywords: ["trust", "score"],
        q: "Trust Score ఎలా పనిచేస్తుంది?",
        a: "ధృవీకరణ, నాణ్యత, విశ్వసనీయత ఆధారంగా 0.60+ Trust Score ఉన్న వెండర్లు మాత్రమే బండిల్స్‌కు అర్హులు.",
      },
      {
        id: "cancel",
        keywords: ["cancel", "status"],
        q: "నిర్ధారణ & రద్దు ఎలా జరుగుతాయి?",
        a: "వెండర్ అభ్యర్థనను అంగీకరించిన తర్వాత తేదీ రిజర్వ్ అవుతుంది. My Bookings లో స్థితిని చూడవచ్చు లేదా రద్దు చేయవచ్చు.",
      },
    ],
  },
  kn: {
    title: "ಬುಕಿಂಗ್ ಸಹಾಯ",
    subtitle: "ಕೆಳಗಿನ ಪ್ರಶ್ನೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ",
    greeting:
      "ನಮಸ್ಕಾರ! TAG-VB ನಲ್ಲಿ ಬುಕಿಂಗ್ ಹೇಗೆ ಮಾಡುವುದು ಎಂದು ತಿಳಿಯಲು ಭಾಷೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ ಮತ್ತು ಕೆಳಗಿನ ಪ್ರಶ್ನೆಯನ್ನು ಕ್ಲಿಕ್ ಮಾಡಿ.",
    placeholder: "bundle, single, trust, cancel ಎಂದು ಟೈಪ್ ಮಾಡಿ...",
    send: "ಕೇಳಿ",
    fallback:
      "ಕ್ಷಮಿಸಿ, ನಾನು ನಿಗದಿತ ಬುಕಿಂಗ್ ಪ್ರಶ್ನೆಗಳಿಗೆ ಮಾತ್ರ ಉತ್ತರಿಸುತ್ತೇನೆ. ದಯವಿಟ್ಟು ಕೆಳಗಿನ ಪ್ರಶ್ನೆಯನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
    faqs: [
      {
        id: "single",
        keywords: ["single", "vendor", "individual"],
        q: "ಒಬ್ಬ ವೆಂಡರ್ ಅನ್ನು ಹೇಗೆ ಬುಕ್ ಮಾಡುವುದು?",
        a: "Explore Vendors ಗೆ ಹೋಗಿ, ವೆಂಡರ್ ಆಯ್ಕೆಮಾಡಿ, ದಿನಾಂಕ, ಅತಿಥಿಗಳ ಸಂಖ್ಯೆ ಮತ್ತು ಸ್ಥಳವನ್ನು ನಮೂದಿಸಿ Request Booking ಕ್ಲಿಕ್ ಮಾಡಿ.",
      },
      {
        id: "bundle",
        keywords: ["bundle", "ga", "optimize"],
        q: "ಆಪ್ಟಿಮೈಸ್ ಮಾಡಿದ ಬಂಡಲ್ ಹೇಗೆ ಬುಕ್ ಮಾಡುವುದು?",
        a: "My Events ನಲ್ಲಿ ನಿಮ್ಮ ಈವೆಂಟ್ ರಚಿಸಿ, Fast Optimized GA ಕ್ಲಿಕ್ ಮಾಡಿ, ನಂತರ Book This Bundle ಒತ್ತಿರಿ.",
      },
      {
        id: "trust",
        keywords: ["trust", "score"],
        q: "Trust Score ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತದೆ?",
        a: "ಪರಿಶೀಲನೆ, ಗುಣಮಟ್ಟ ಮತ್ತು ವಿಮರ್ಶೆಗಳ ಆಧಾರದ ಮೇಲೆ 0.60+ Trust Score ಇರುವ ವೆಂಡರ್‌ಗಳು ಮಾತ್ರ ಬಂಡಲ್‌ಗೆ ಅರ್ಹರು.",
      },
      {
        id: "cancel",
        keywords: ["cancel", "status"],
        q: "ದೃಢೀಕರಣ ಮತ್ತು ರದ್ದತಿ ಹೇಗೆ?",
        a: "ವೆಂಡರ್ ವಿನಂತಿಯನ್ನು ಒಪ್ಪಿಕೊಂಡ ನಂತರ ದಿನಾಂಕ ಕಾಯ್ದಿರಿಸಲಾಗುತ್ತದೆ. My Bookings ನಲ್ಲಿ ಸ್ಥಿತಿಯನ್ನು ನೋಡಬಹುದು ಅಥವಾ ರದ್ದು ಮಾಡಬಹುದು.",
      },
    ],
  },
  ml: {
    title: "ബുക്കിംഗ് സഹായം",
    subtitle: "താഴെയുള്ള ചോദ്യം തിരഞ്ഞെടുക്കുക",
    greeting:
      "നമസ്കാരം! TAG-VB-ൽ എങ്ങനെ ബുക്ക് ചെയ്യാമെന്ന് അറിയാൻ ഭാഷ തിരഞ്ഞെടുത്ത് താഴെയുള്ള ചോദ്യത്തിൽ ക്ലിക്ക് ചെയ്യുക.",
    placeholder: "bundle, single, trust, cancel എന്ന് ടൈപ്പ് ചെയ്യുക...",
    send: "ചോദിക്കുക",
    fallback:
      "ക്ഷമിക്കണം, നിശ്ചിത ബുക്കിംഗ് ചോദ്യങ്ങൾക്ക് മാത്രമേ ഉത്തരം നൽകാൻ കഴിയൂ. താഴെയുള്ള ചോദ്യങ്ങൾ തിരഞ്ഞെടുക്കുക.",
    faqs: [
      {
        id: "single",
        keywords: ["single", "vendor", "individual"],
        q: "ഒരു വെൻഡറെ എങ്ങനെ ബുക്ക് ചെയ്യാം?",
        a: "Explore Vendors-ൽ പോയി ഒരു വെൻഡറെ തിരഞ്ഞെടുക്കുക, തീയതി, അതിഥികളുടെ എണ്ണം, സ്ഥലം എന്നിവ നൽകി Request Booking ക്ലിക്ക് ചെയ്യുക.",
      },
      {
        id: "bundle",
        keywords: ["bundle", "ga", "optimize"],
        q: "ഒപ്റ്റിമൈസ് ചെയ്ത ബണ്ടിൽ എങ്ങനെ ബുക്ക് ചെയ്യാം?",
        a: "My Events-ൽ ഇവന്റ് സൃഷ്ടിച്ച് Fast Optimized GA ക്ലിക്ക് ചെയ്യുക, തുടർന്ന് Book This Bundle അമർത്തുക.",
      },
      {
        id: "trust",
        keywords: ["trust", "score"],
        q: "Trust Score എങ്ങനെയാണ് പ്രവർത്തിക്കുന്നത്?",
        a: "വെരിഫിക്കേഷൻ, ഗുണമേന്മ, റിവ്യൂകൾ എന്നിവ അടിസ്ഥാനമാക്കി 0.60+ Trust Score ഉള്ള വെൻഡർമാർക്ക് മാത്രമേ ബണ്ടിലിൽ ഉൾപ്പെടാൻ കഴിയൂ.",
      },
      {
        id: "cancel",
        keywords: ["cancel", "status"],
        q: "കൺഫർമേഷനും റദ്ദാക്കലും എങ്ങനെ?",
        a: "വെൻഡർ അഭ്യർത്ഥന സ്വീകരിച്ചാൽ തീയതി റിസർവ് ചെയ്യപ്പെടും. My Bookings-ൽ സ്റ്റാറ്റസ് കാണാനോ റദ്ദാക്കാനോ കഴിയും.",
      },
    ],
  },
  bn: {
    title: "বুকিং সহায়তা",
    subtitle: "নিচের যেকোনো প্রশ্ন নির্বাচন করুন",
    greeting:
      "নমস্কার! TAG-VB-তে কীভাবে বুকিং করবেন তা জানতে ভাষা বেছে নিন এবং নিচের প্রশ্নে ক্লিক করুন।",
    placeholder: "যেমন: bundle, single, trust, cancel লিখুন...",
    send: "জিজ্ঞাসা",
    fallback:
      "দুঃখিত, আমি কেবল নির্ধারিত বুকিং প্রশ্নের উত্তর দিই। অনুগ্রহ করে নিচের একটি প্রশ্ন বেছে নিন।",
    faqs: [
      {
        id: "single",
        keywords: ["single", "vendor", "individual"],
        q: "একজন ভেন্ডর কীভাবে বুক করবেন?",
        a: "Explore Vendors-এ যান, একটি ভেন্ডর বেছে নিন, তারিখ, অতিথির সংখ্যা ও স্থান লিখে Request Booking ক্লিক করুন।",
      },
      {
        id: "bundle",
        keywords: ["bundle", "ga", "optimize"],
        q: "অপ্টিমাইজড বান্ডিল কীভাবে বুক করবেন?",
        a: "My Events-এ ইভেন্ট তৈরি করুন, Fast Optimized GA ক্লিক করুন এবং পছন্দের বান্ডিলে Book This Bundle চাপুন।",
      },
      {
        id: "trust",
        keywords: ["trust", "score"],
        q: "Trust Score কীভাবে কাজ করে?",
        a: "যাচাইকরণ, মান ও রিভিউর ভিত্তিতে 0.60+ Trust Score থাকা ভেন্ডররাই কেবল বান্ডিলে অন্তর্ভুক্ত হন।",
      },
      {
        id: "cancel",
        keywords: ["cancel", "status"],
        q: "নিশ্চিতকরণ ও বাতিল কীভাবে হয়?",
        a: "ভেন্ডর অনুরোধ গ্রহণ করলে তারিখ সংরক্ষিত হয়। My Bookings থেকে স্ট্যাটাস দেখা বা বাতিল করা যায়।",
      },
    ],
  },
  mr: {
    title: "बुकिंग मदत सहाय्यक",
    subtitle: "खालीलपैकी एक प्रश्न निवडा",
    greeting:
      "नमस्कार! TAG-VB वर बुकिंग कशी करावी हे जाणून घेण्यासाठी भाषा निवडा आणि खालील प्रश्नावर क्लिक करा.",
    placeholder: "उदा. bundle, single, trust, cancel टाइप करा...",
    send: "विचारा",
    fallback:
      "क्षमस्व, मी फक्त बुकिंग संबंधित ठरलेल्या प्रश्नांची उत्तरे देतो. कृपया खालीलपैकी एक पर्याय निवडा.",
    faqs: [
      {
        id: "single",
        keywords: ["single", "vendor", "individual"],
        q: "एक व्हेंडर कसा बुक करावा?",
        a: "Explore Vendors वर जा, व्हेंडर निवडा, तारीख, पाहुण्यांची संख्या आणि ठिकाण टाकून Request Booking वर क्लिक करा.",
      },
      {
        id: "bundle",
        keywords: ["bundle", "ga", "optimize"],
        q: "ऑप्टिमाइझ्ड बंडल कसा बुक करावा?",
        a: "My Events मध्ये इव्हेंट तयार करा, Fast Optimized GA दाबा आणि योग्य बंडलवर Book This Bundle क्लिक करा.",
      },
      {
        id: "trust",
        keywords: ["trust", "score"],
        q: "Trust Score कसे काम करते?",
        a: "पडताळणी, गुणवत्ता आणि रिव्ह्यूजच्या आधारे 0.60+ Trust Score असलेले व्हेंडर्सच बंडलसाठी पात्र ठरतात.",
      },
      {
        id: "cancel",
        keywords: ["cancel", "status"],
        q: "निश्चिती आणि रद्द कसे होते?",
        a: "व्हेंडरने विनंती स्वीकारल्यावर तारीख राखीव होते. My Bookings मध्ये स्थिती पाहता किंवा बुकिंग रद्द करता येते.",
      },
    ],
  },
};

export default function BookingHelpChatbot() {
  const [open, setOpen] = useState(false);
  const [lang, setLang] = useState("en");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState([]);

  const t = COPY[lang] || COPY.en;

  const handleFaqClick = (faq) => {
    setMessages((prev) => [
      ...prev,
      { role: "user", text: faq.q },
      { role: "bot", text: faq.a },
    ]);
  };

  const handleSend = (e) => {
    e.preventDefault();
    const query = input.trim();
    if (!query) return;
    const lower = query.toLowerCase();
    const matched = t.faqs.find(
      (f) =>
        f.q.toLowerCase().includes(lower) ||
        f.keywords.some((kw) => lower.includes(kw))
    );
    setMessages((prev) => [
      ...prev,
      { role: "user", text: query },
      { role: "bot", text: matched ? matched.a : t.fallback },
    ]);
    setInput("");
  };

  return (
    <div className="chatbot-anchor">
      {open && (
        <section className="chatbot-panel card" aria-label={t.title}>
          <div className="chatbot-header">
            <div>
              <strong style={{ display: "block", fontSize: "0.95rem" }}>{t.title}</strong>
              <span className="muted-text" style={{ fontSize: "0.75rem" }}>
                {t.subtitle}
              </span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
              <select
                aria-label="Select chatbot language"
                className="form-select"
                style={{ padding: "0.25rem 0.45rem", fontSize: "0.78rem", width: "auto" }}
                value={lang}
                onChange={(e) => {
                  setLang(e.target.value);
                  setMessages([]);
                }}
              >
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setOpen(false)}
                aria-label="Close booking assistant"
              >
                ✕
              </button>
            </div>
          </div>

          <div className="chatbot-messages">
            <div className="chatbot-msg bot">{t.greeting}</div>
            {messages.map((m, idx) => (
              <div key={idx} className={`chatbot-msg ${m.role}`}>
                {m.text}
              </div>
            ))}
          </div>

          <div className="chatbot-quick-list">
            {t.faqs.map((faq) => (
              <button
                key={faq.id}
                type="button"
                className="chatbot-quick-btn"
                onClick={() => handleFaqClick(faq)}
              >
                {faq.q}
              </button>
            ))}
          </div>

          <form onSubmit={handleSend} className="chatbot-input-row">
            <input
              type="text"
              className="form-input"
              placeholder={t.placeholder}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              style={{ fontSize: "0.84rem", padding: "0.45rem 0.65rem" }}
            />
            <button type="submit" className="btn btn-primary btn-sm">
              {t.send}
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        className="btn btn-primary chatbot-fab"
        onClick={() => setOpen((prev) => !prev)}
        aria-expanded={open}
        aria-label="Booking Help Assistant"
      >
        <SparklesIcon size={16} />
        <span>{open ? "Close Help" : "Booking Help"}</span>
      </button>
    </div>
  );
}
