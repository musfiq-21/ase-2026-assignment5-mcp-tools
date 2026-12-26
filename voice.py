"""Turns a spoken Bangla or Banglish question into words the notices actually use."""
import re

from retrieval.text import tok_stem

# (what people say, the words the notices use). Built from the topics in data/notices.jsonl.
# shortcut: a hand-written list, words missing here are not translated; use hybrid search if misses grow.
TERMS = [
    # exams and results
    ("মিডটার্ম|মিড টার্ম|মিড", "midterm"),
    ("ফাইনাল|চূড়ান্ত", "final"),
    ("final", "চূড়ান্ত"),
    ("পরীক্ষা|porikkha|porikha|exam", "examination পরীক্ষা"),
    ("রুটিন|routine", "routine schedule"),
    ("ক্লাস টেস্ট|class test", "class test"),
    ("ফলাফল|রেজাল্ট|result|folafol", "results published"),
    ("প্রশ্ন|proshno", "question paper"),
    ("ফরম পূরণ|ফর্ম ফিলাপ|form fillup|form fill up", "ফরম পূরণ form fill-up"),
    # money
    ("ফি|বেতন|fee|beton", "fee ফি"),
    ("জরিমানা|jorimana|fine", "late fee"),
    ("দেরি|deri|বিলম্ব", "late overdue"),
    ("বৃত্তি|স্কলারশিপ|britti|scholarship", "scholarship"),
    ("উপবৃত্তি|স্টাইপেন্ড|upobritti|stipend", "stipend need-based"),
    # classes and courses
    ("সেমিস্টার|semester", "semester সেমিস্টার"),
    ("ক্লাস|class", "class ক্লাস"),
    ("মেকআপ|মেক আপ|makeup|make up", "makeup"),
    ("বাতিল|batil|cancel", "cancelled বাতিল"),
    ("কোর্স|course", "কোর্স course"),
    ("নিবন্ধন|রেজিস্ট্রেশন|nibondhon|registration", "নিবন্ধন registration"),
    ("মেশিন লার্নিং", "machine learning"),
    ("ডিস্ট্রিবিউটেড", "distributed systems"),
    ("আর্কিটেকচার", "architecture"),
    ("ডেটাবেজ|ডাটাবেজ", "database"),
    ("ল্যাব", "lab"),
    ("রুম|কক্ষ", "room"),
    # programmes, projects, careers
    ("ভর্তি|vorti|bhorti|admission", "admission"),
    ("এমএসএসই|এম এস এস ই", "msse"),
    ("বিএসএসই|বি এস এস ই", "bsse"),
    ("পিজিডিএসই", "pgdse"),
    ("এসপিএল|এস পি এল", "spl software project lab"),
    ("ডিফেন্স|defense", "defence"),
    ("থিসিস", "thesis"),
    ("রিপোর্ট|প্রতিবেদন", "report"),
    ("ফরম্যাট", "format"),
    ("ইন্টার্নশিপ|ইন্টার্ন", "internship attachment"),
    ("সেমিনার", "seminar"),
    ("কর্মশালা|ওয়ার্কশপ|kormoshala", "workshop"),
    ("টিএ|শিক্ষা সহকারী", "teaching assistant"),
    # campus life
    ("লাইব্রেরি|গ্রন্থাগার|pathagar", "library"),
    ("বই|boi", "books"),
    ("হল|hall", "আবাসিক হলে"),
    ("সিট|seat", "সিট বরাদ্দ"),
    ("আইডি|আইডি কার্ড|id card", "পরিচয়পত্র"),
    ("বাস|bus", "বাস সময়সূচি"),
    ("উত্তরা|uttara", "উত্তরা"),
    ("মিরপুর|mirpur", "মিরপুর"),
    ("ওয়াইফাই|ওয়াই ফাই|wifi", "wi-fi"),
    ("হারানো|হারিয়ে|harano|hariye", "lost found হারানো"),
    ("ধার|ফেরত|ferot", "return loan ফেরত"),
    ("প্রতিযোগিতা|contest|competition|protijogita", "প্রতিযোগিতা"),
    ("প্রোগ্রামিং|programming", "প্রোগ্রামিং programming"),
    ("ক্লাব", "club"),
    ("ক্রীড়া|খেলা|khela|sports", "ক্রীড়া"),
    # holidays and applying
    ("ছুটি|chuti|chhuti|holiday|vacation", "ছুটি"),
    ("শীত|শীতকালীন|shit|winter", "শীতকালীন"),
    ("বিজয় দিবস|bijoy dibosh|victory day", "বিজয় দিবস"),
    ("আবেদন|abedon|apply|application", "apply আবেদন"),
    ("শেষ তারিখ|last date|deadline", "last date শেষ তারিখ"),
    ("সিএসই|সি এস ই", "cse"),
]

# Question words and endings that say nothing about the topic.
FILLER = set(tok_stem(
    "কবে কখন কত কয়টা কী কি কোথায় কোন কে কীভাবে কিভাবে করব করতে হবে দিতে দিয়েছে লাগে লাগবে যাবে জন্য টাকা "
    "গেলে হলে দিলে থেকে আছে নাকি পাওয়ার "
    "kobe kokhon koto koyta ki kothay kon er e te ta theke jonno taka lagbe lage dite dibe dile kore korbo kivabe "
    "hobe ache naki shuru"))

NUMBERS = {word: value for value, words in {
    0: "শূন্য shunno zero", 1: "এক ek one", 2: "দুই dui two", 3: "তিন tin three থ্রি", 4: "চার char four",
    5: "পাঁচ pach panch five", 6: "ছয় choy six", 11: "এগারো egaro eleven", 12: "বারো baro twelve",
    15: "পনেরো পনের ponero fifteen", 16: "ষোলো ষোল sholo sixteen", 22: "বাইশ baish",
    31: "একত্রিশ ektrish", 32: "বত্রিশ botrish", 41: "একচল্লিশ ekchollish",
}.items() for word in words.split()}
TENS = {"twenty": 20, "thirty": 30, "forty": 40}
THOUSAND = {"হাজার", "hajar", "thousand"}
HUNDRED = ("শো", "শ", "sho", "so")
WORD = re.compile(r"[\w\u0980-\u09FF]+")


def spoken_course_codes(text, codes):
    """Replace number words by digits when, together, they spell a known course code."""
    words = list(WORD.finditer(text.lower()))
    for start in range(len(words)):
        for end in range(min(len(words), start + 5), start + 1, -1):
            code = _number([w.group() for w in words[start:end]], codes)
            if code:
                a, b = words[start].start(), words[end - 1].end()
                return text[:a] + code + spoken_course_codes(text[b:], codes)
    return text


def _number(words, codes):
    total, part, digits, last_ten = 0, 0, "", False
    for w in words:
        if w in THOUSAND:
            total, part, last_ten = total + part * 1000, 0, False
            continue
        if w == "hundred":
            total, part, last_ten = total + part * 100, 0, False
            continue
        if w in TENS:
            value, last_ten = TENS[w], True
            part, digits = part + value, digits + str(value)
            continue
        if w in NUMBERS:
            value = NUMBERS[w]
            if last_ten and value < 10:
                digits = digits[:-1] + str(value)
            else:
                digits += str(value)
            part, last_ten = part + value, False
            continue
        root = next((w[: -len(s)] for s in HUNDRED if w.endswith(s) and w[: -len(s)] in NUMBERS), None)
        if root is None:
            return None
        total, last_ten = total + NUMBERS[root] * 100, False
    return next((c for c in (str(total + part), digits) if c in codes), None)


def _says(tokens, phrase):
    """True when the phrase's words appear in a row. Longer Latin words may carry an ending (scholarship-er)."""
    def same(token, word):
        return token == word or (word.isascii() and len(word) >= 4 and token.startswith(word) and len(token) - len(word) <= 3)
    return any(all(same(t, w) for t, w in zip(tokens[i:], phrase))
               for i in range(len(tokens) - len(phrase) + 1))


_COMPILED = [([tok_stem(p) for p in said.split("|")], notice_words) for said, notice_words in TERMS]


def expand(question, codes):
    """The question without filler words, plus the notices' own words for every topic it mentions."""
    tokens = tok_stem(spoken_course_codes(question, codes))
    out = [t for t in tokens if t not in FILLER] or list(tokens)
    for phrases, notice_words in _COMPILED:
        if any(_says(tokens, p) for p in phrases):
            out += [w for w in tok_stem(notice_words) if w not in out]
    return " ".join(out)
