"""Lightweight explainable sentiment + topic mining for guest and event feedback."""
import re

POS = set("""great excellent amazing wonderful lovely perfect friendly helpful clean comfortable delicious spotless
superb fantastic beautiful enjoyed love loved awesome polite quick tasty cozy relaxing recommend recommended
outstanding smooth professional warm pleasant fresh welcoming impressed""".split())
NEG = set("""bad poor terrible awful dirty rude slow noisy broken cold horrible disappointing disappointed worst
smelly stained uncomfortable overpriced late expensive stale unhelpful delay delayed leak leaking mold mould
cockroach bugs unprofessional lost never refund complaint complain crowded loud""".split())
NEGATORS = {"not", "no", "never", "hardly", "isn't", "wasn't", "don't", "didn't", "without"}
BOOST = {"very", "extremely", "really", "so", "absolutely", "super"}
TOPICS = {
    "cleanliness": ["clean", "dirty", "spotless", "stained", "smelly", "mold", "mould", "dust", "bugs", "cockroach"],
    "service": ["staff", "service", "reception", "friendly", "rude", "helpful", "check-in", "checkin", "concierge"],
    "food": ["food", "breakfast", "dinner", "restaurant", "delicious", "tasty", "stale", "menu", "buffet", "drinks"],
    "room": ["room", "bed", "bathroom", "shower", "ac", "aircon", "tv", "wifi", "towel", "pillow"],
    "noise": ["noise", "noisy", "loud", "quiet"],
    "price": ["price", "expensive", "overpriced", "value", "cheap"],
    "events": ["event", "venue", "hall", "stage", "sound", "conference", "wedding", "catering"],
}


def analyze(text, rating=None):
    words = re.findall(r"[a-z']+", (text or "").lower())
    score, hits = 0.0, []
    for i, w in enumerate(words):
        val = 1 if w in POS else -1 if w in NEG else 0
        if not val:
            continue
        prev = words[max(0, i - 3):i]
        if any(p in NEGATORS for p in prev):
            val *= -0.8
        if prev and prev[-1] in BOOST:
            val *= 1.4
        score += val
        hits.append(w)
    norm = max(-1.0, min(1.0, score / (len(hits) + 1.5))) if hits else 0.0
    if rating:                                # blend the explicit star rating when available
        norm = 0.6 * norm + 0.4 * ((rating - 3) / 2)
    label = "positive" if norm > 0.2 else "negative" if norm < -0.2 else "neutral"
    topics = [t for t, kws in TOPICS.items() if any(k in words or k in (text or "").lower() for k in kws)]
    return {"score": round(norm, 2), "label": label, "topics": topics, "keywords": hits[:8]}


def draft_reply(label, topics, name="Guest"):
    focus = f" regarding {' and '.join(topics[:2])}" if topics else ""
    if label == "negative":
        return (f"Dear {name}, thank you for your honest feedback and please accept our sincere apologies{focus}. "
                "This is not the standard we hold ourselves to. Our manager will contact you personally to make this right.")
    if label == "positive":
        return (f"Dear {name}, thank you for the kind words{focus}! We have shared them with the whole team "
                "and look forward to welcoming you back soon.")
    return f"Dear {name}, thank you for staying with us. We value your feedback{focus} and are always looking to improve."


def topic_summary(feedback_qs):
    agg = {}
    for f in feedback_qs:
        for t in filter(None, [x.strip() for x in f.topics.split(",")]):
            a = agg.setdefault(t, [0, 0.0])
            a[0] += 1
            a[1] += f.sentiment_score
    return sorted(({"topic": t, "mentions": n, "avg": round(s / n, 2)} for t, (n, s) in agg.items()),
                  key=lambda x: -x["mentions"])
