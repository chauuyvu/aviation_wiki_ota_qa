import time
import random
import re
from collections import defaultdict
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

random.seed(42)
np.random.seed(42)

# ==============================================================================
# C1 & C2: AVIATION SEMANTIC TREE MODEL & WIKI-STYLE KNOWLEDGE REPRESENTATION
# ==============================================================================
SYNONYM_MAP = {
    "vietnam airlines": ["vna", "hãng quốc gia", "vietnam airline"],
    "vietjet air": ["vj", "vietjet", "hãng giá rẻ vj"],
    "bamboo airways": ["qh", "bamboo", "tre việt"],
    "vietravel airlines": ["vu", "vietravel"],
    "carry_on_baggage": ["hành lý xách tay", "carry-on baggage", "carry-on", "cabin baggage", "xách tay", "hand luggage"],
    "checked_baggage": ["hành lý ký gửi", "checked baggage", "ký gửi", "hold luggage"],
    "ticket_refund": ["hoàn vé", "ticket refund", "refund", "trả vé", "hủy vé lấy lại tiền"],
    "ticket_change": ["đổi vé", "đổi ngày bay", "ticket change", "reschedule", "change flight", "đổi giờ bay"],
    "checkin_policy": ["làm thủ tục", "check-in", "quầy thủ tục", "boarding pass", "checkin"],
    "economy_saver": ["phổ thông tiết kiệm", "economy saver", "vé siêu tiết kiệm", "hạng tiết kiệm", "hạng eco"],
    "economy_flex": ["phổ thông linh hoạt", "economy flex", "hạng linh hoạt", "deluxe"],
    "business": ["hạng thương gia", "thương gia", "business class", "skyboss", "business"]
}

KG_RELATIONS = {
    "carry_on_baggage": ["liquid_restriction", "oversize_fee", "cabin_dimensions"],
    "checked_baggage": ["oversize_fee", "special_baggage", "excess_weight_fee"],
    "ticket_refund": ["refund_processing_time", "no_show_penalty", "credit_shell"],
    "ticket_change": ["fare_difference_rule", "no_show_penalty", "change_deadline"],
    "checkin_policy": ["boarding_gate_close", "id_document_requirement", "online_checkin"]
}

AIRLINES = ["vietnam airlines", "vietjet air", "bamboo airways", "vietravel airlines"]
SERVICES = ["carry_on_baggage", "checked_baggage", "ticket_refund", "ticket_change", "checkin_policy"]
FARE_CLASSES = ["economy_saver", "economy_flex", "business"]

POLICY_RULES = {
    "vietnam airlines": {
        "carry_on_baggage": {
            "economy_saver": ("12kg total (1 piece 10kg + 1 accessory 2kg)", "10kg total (old 2023 rule)"),
            "economy_flex": ("12kg total (1 piece 10kg + 1 accessory 2kg)", "10kg total (old 2023 rule)"),
            "business": ("18kg total (2 pieces + 1 accessory)", "14kg total (old 2023 rule)")
        },
        "checked_baggage": {
            "economy_saver": ("0kg included (must purchase extra)", "23kg included (old 2023 rule)"),
            "economy_flex": ("23kg (1 piece) included free", "20kg included (old 2023 rule)"),
            "business": ("32kg (1 piece) included free", "30kg included (old 2023 rule)")
        },
        "ticket_refund": {
            "economy_saver": ("Non-refundable", "Refundable with 600,000 VND fee (old 2023 rule)"),
            "economy_flex": ("Refundable with 360,000 VND fee", "Refundable with 500,000 VND fee (old 2023 rule)"),
            "business": ("Refundable with 360,000 VND fee before departure", "Free refund (old 2023 rule)")
        },
        "ticket_change": {
            "economy_saver": ("Change allowed with 360,000 VND fee + fare difference", "Not permitted (old 2023 rule)"),
            "economy_flex": ("Free change before departure + fare difference", "360,000 VND fee (old 2023 rule)"),
            "business": ("Free unlimited changes + fare difference", "100,000 VND fee (old 2023 rule)")
        },
        "checkin_policy": {
            "economy_saver": ("Counter closes 40 minutes before domestic departure", "Counter closes 30 minutes (old 2023 rule)"),
            "economy_flex": ("Counter closes 40 minutes before domestic departure; online check-in 24h prior", "Counter closes 30 minutes (old 2023 rule)"),
            "business": ("Priority counter closes 40 minutes before domestic departure", "Priority counter closes 30 minutes (old 2023 rule)")
        }
    },
    "vietjet air": {
        "carry_on_baggage": {
            "economy_saver": ("7kg carry-on baggage included", "7kg + 2kg small bag (old 2023 rule)"),
            "economy_flex": ("7kg carry-on baggage (Deluxe up to 10kg)", "7kg strict limit (old 2023 rule)"),
            "business": ("14kg carry-on baggage for SkyBoss Business", "10kg carry-on (old 2023 rule)")
        },
        "checked_baggage": {
            "economy_saver": ("0kg checked baggage (paid add-on only)", "15kg promotional (old 2023 rule)"),
            "economy_flex": ("20kg checked baggage included (Deluxe)", "15kg included (old 2023 rule)"),
            "business": ("40kg checked baggage + 1 golf set (SkyBoss Business)", "30kg checked baggage (old 2023 rule)")
        },
        "ticket_refund": {
            "economy_saver": ("Non-refundable; credit shell only if flight delayed > 5h", "Non-refundable strictly (old 2023 rule)"),
            "economy_flex": ("Refund to credit shell valid 365 days with fee", "No credit shell (old 2023 rule)"),
            "business": ("Refund to credit shell valid 2 years", "Refund to credit shell valid 1 year (old 2023 rule)")
        },
        "ticket_change": {
            "economy_saver": ("Change allowed at least 3h prior with 350,000 VND fee + fare diff", "Change fee 450,000 VND (old 2023 rule)"),
            "economy_flex": ("Free flight/date change + fare difference", "350,000 VND fee (old 2023 rule)"),
            "business": ("Free flight/date/route change + fare difference", "Free change up to 6h prior (old 2023 rule)")
        },
        "checkin_policy": {
            "economy_saver": ("Domestic check-in closes 40 minutes before departure", "Closes 35 minutes (old 2023 rule)"),
            "economy_flex": ("Priority check-in closes 40 minutes before departure", "Closes 35 minutes (old 2023 rule)"),
            "business": ("Dedicated SkyBoss check-in closes 40 minutes prior", "Closes 30 minutes (old 2023 rule)")
        }
    },
    "bamboo airways": {
        "carry_on_baggage": {
            "economy_saver": ("7kg carry-on baggage", "7kg + 1 laptop bag (old 2023 rule)"),
            "economy_flex": ("7kg carry-on baggage", "7kg + 1 laptop bag (old 2023 rule)"),
            "business": ("14kg carry-on (2 pieces x 7kg)", "14kg carry-on (old 2023 rule)")
        },
        "checked_baggage": {
            "economy_saver": ("0kg checked baggage included", "20kg included (old 2023 rule)"),
            "economy_flex": ("20kg checked baggage included", "25kg included (old 2023 rule)"),
            "business": ("40kg checked baggage included", "30kg included (old 2023 rule)")
        },
        "ticket_refund": {
            "economy_saver": ("Non-refundable", "Refundable with 500,000 VND fee (old 2023 rule)"),
            "economy_flex": ("Refundable with 400,000 VND fee before departure", "300,000 VND fee (old 2023 rule)"),
            "business": ("Refundable with 300,000 VND fee", "Free refund (old 2023 rule)")
        },
        "ticket_change": {
            "economy_saver": ("Not permitted for Economy Saver Max", "350,000 VND fee (old 2023 rule)"),
            "economy_flex": ("Free change before departure + fare difference", "200,000 VND fee (old 2023 rule)"),
            "business": ("Free change + fare difference", "Free change (old 2023 rule)")
        },
        "checkin_policy": {
            "economy_saver": ("Counter closes 40 minutes before domestic flights", "Counter closes 30 minutes (old 2023 rule)"),
            "economy_flex": ("Counter closes 40 minutes before domestic flights", "Counter closes 30 minutes (old 2023 rule)"),
            "business": ("Business counter closes 40 minutes before domestic flights", "Counter closes 30 minutes (old 2023 rule)")
        }
    },
    "vietravel airlines": {
        "carry_on_baggage": {
            "economy_saver": ("7kg carry-on baggage", "7kg carry-on (old 2023 rule)"),
            "economy_flex": ("12kg carry-on baggage", "10kg carry-on (old 2023 rule)"),
            "business": ("12kg carry-on baggage (Premium)", "10kg carry-on (old 2023 rule)")
        },
        "checked_baggage": {
            "economy_saver": ("0kg checked baggage", "15kg included (old 2023 rule)"),
            "economy_flex": ("20kg checked baggage included", "20kg included (old 2023 rule)"),
            "business": ("30kg checked baggage included", "25kg included (old 2023 rule)")
        },
        "ticket_refund": {
            "economy_saver": ("Non-refundable", "Non-refundable (old 2023 rule)"),
            "economy_flex": ("Refundable to travel voucher with 350,000 VND fee", "450,000 VND fee (old 2023 rule)"),
            "business": ("Refundable with 300,000 VND fee", "350,000 VND fee (old 2023 rule)")
        },
        "ticket_change": {
            "economy_saver": ("Change allowed 3h prior with 350,000 VND fee + fare diff", "400,000 VND fee (old 2023 rule)"),
            "economy_flex": ("Free change 3h prior + fare difference", "250,000 VND fee (old 2023 rule)"),
            "business": ("Free change 3h prior + fare difference", "Free change (old 2023 rule)")
        },
        "checkin_policy": {
            "economy_saver": ("Check-in counter closes 40 minutes before departure", "Closes 30 minutes (old 2023 rule)"),
            "economy_flex": ("Check-in counter closes 40 minutes before departure", "Closes 30 minutes (old 2023 rule)"),
            "business": ("Priority check-in closes 40 minutes before departure", "Closes 30 minutes (old 2023 rule)")
        }
    }
}

policies = []
doc_id = 0
for airline in AIRLINES:
    for service in SERVICES:
        for fare in FARE_CLASSES:
            active_rule, old_rule = POLICY_RULES[airline][service][fare]
            for valid_from, valid_to, rule_txt in [(2025, 2026, active_rule), (2022, 2024, old_rule)]:
                doc_id += 1
                policies.append({
                    "id": f"P{doc_id:03d}",
                    "airline": airline,
                    "service": service,
                    "fare_class": fare,
                    "valid_from": valid_from,
                    "valid_to": valid_to,
                    "tree_path": f"Aviation > {airline} > {service} > {fare}",
                    "kg_links": KG_RELATIONS.get(service, []),
                    "fact": rule_txt,
                    "text": f"Airline policy for {airline}, service {service.replace('_', ' ')}, fare class {fare.replace('_', ' ')}: {rule_txt}. Effective {valid_from}-{valid_to}."
                })

# ==============================================================================
# BENCHMARK QUERY DATASET (N = 180 Queries across 3 Tiers + Realistic Ambiguity)
# ==============================================================================
queries = []
q_id = 0

# Tier 1: Single-Condition Canonical Queries (60 queries)
for _ in range(60):
    airline, service, fare = random.choice(AIRLINES), random.choice(SERVICES), random.choice(FARE_CLASSES)
    target = [p for p in policies if p["airline"] == airline and p["service"] == service and p["fare_class"] == fare and p["valid_to"] == 2026][0]
    q_id += 1
    queries.append({
        "qid": f"Q{q_id:03d}", "tier": "Tier 1 (Single-Condition)",
        "query": f"What is the {service.replace('_', ' ')} policy for {airline} {fare.replace('_', ' ')}?",
        "ref_year": 2026, "gt_id": target["id"], "gt_airline": airline, "gt_service": service, "gt_fare": fare
    })

# Tier 2: Multi-Condition & Wiki-Synonym Queries (60 queries, 10% colloquial/underspecified)
for i in range(60):
    airline, service, fare = random.choice(AIRLINES), random.choice(SERVICES), random.choice(FARE_CLASSES)
    a_syn, s_syn, f_syn = random.choice(SYNONYM_MAP[airline]), random.choice(SYNONYM_MAP[service]), random.choice(SYNONYM_MAP[fare])
    target = [p for p in policies if p["airline"] == airline and p["service"] == service and p["fare_class"] == fare and p["valid_to"] == 2026][0]
    q_id += 1
    if i % 10 == 0:
        # Underspecified colloquial query (omits explicit fare keyword, relies on context/ranking)
        q_text = f"Đi {a_syn} vé rẻ nhất thì {s_syn} được quy định thế nào?"
        target = [p for p in policies if p["airline"] == airline and p["service"] == service and p["fare_class"] == "economy_saver" and p["valid_to"] == 2026][0]
        fare = "economy_saver"
    else:
        q_text = f"Cho hỏi quy định {s_syn} của {a_syn} cho vé {f_syn} hiện nay là bao nhiêu?"
    queries.append({
        "qid": f"Q{q_id:03d}", "tier": "Tier 2 (Multi-Condition & Synonyms)",
        "query": q_text, "ref_year": 2026, "gt_id": target["id"], "gt_airline": airline, "gt_service": service, "gt_fare": fare
    })

# Tier 3: Temporal & Cross-Airline Trap Queries (60 queries, 10% tricky comparative phrasing)
for i in range(60):
    airline = random.choice(AIRLINES)
    other_airline = random.choice([a for a in AIRLINES if a != airline])
    service, fare = random.choice(SERVICES), random.choice(FARE_CLASSES)
    a_syn, s_syn, f_syn = random.choice(SYNONYM_MAP[airline]), random.choice(SYNONYM_MAP[service]), random.choice(SYNONYM_MAP[fare])
    if i % 10 == 0:
        ref_year = 2026
        # Tricky cross-airline trap mentioning competitor first
        q_text = f"So với {other_airline}, quy định {s_syn} hạng {f_syn} của {a_syn} năm 2026 là gì?"
    elif i % 2 == 0:
        ref_year = 2026
        q_text = f"Năm 2026 quy định {s_syn} hạng {f_syn} của {a_syn} có còn giống năm 2023 không? Chính sách mới áp dụng thế nào?"
    else:
        ref_year = 2023
        q_text = f"Quy định cũ năm 2023 về {s_syn} của {a_syn} hạng {f_syn} là gì?"
    target = [p for p in policies if p["airline"] == airline and p["service"] == service and p["fare_class"] == fare and p["valid_from"] <= ref_year <= p["valid_to"]][0]
    q_id += 1
    queries.append({
        "qid": f"Q{q_id:03d}", "tier": "Tier 3 (Temporal & Cross-Airline Traps)",
        "query": q_text, "ref_year": ref_year, "gt_id": target["id"], "gt_airline": airline, "gt_service": service, "gt_fare": fare
    })

# ==============================================================================
# VECTOR INDICES (Simulating pgvector)
# ==============================================================================
flat_vectorizer = TfidfVectorizer(ngram_range=(1, 2))
flat_matrix = flat_vectorizer.fit_transform([p["text"] for p in policies])

enriched_texts = [
    p["tree_path"] + " " + p["text"] + " " + " ".join(
        SYNONYM_MAP[p["airline"]] + SYNONYM_MAP[p["service"]] + SYNONYM_MAP[p["fare_class"]] + p["kg_links"]
    )
    for p in policies
]
sem_vectorizer = TfidfVectorizer(ngram_range=(1, 2))
sem_matrix = sem_vectorizer.fit_transform(enriched_texts)

# ==============================================================================
# NLU ENTITY EXTRACTOR (Global Longest-Match Wiki Synonym Resolution - C2)
# ==============================================================================
def build_term_index(candidates):
    pairs = []
    for canon in candidates:
        for term in [canon, canon.replace("_", " ")] + SYNONYM_MAP[canon]:
            pairs.append((term.lower(), canon))
    # Sort globally by term length descending to prevent substring collisions
    return sorted(pairs, key=lambda x: len(x[0]), reverse=True)

AIRLINE_TERMS = build_term_index(AIRLINES)
SERVICE_TERMS = build_term_index(SERVICES)
FARE_TERMS = build_term_index(FARE_CLASSES)

def extract_entities(query_text, default_year=2026):
    q_low = query_text.lower()
    entities = {"airline": None, "service": None, "fare_class": None, "year": default_year}

    if "2026" in q_low or "hiện nay" in q_low or "mới" in q_low:
        entities["year"] = 2026
    elif "2023" in q_low or "cũ" in q_low:
        entities["year"] = 2023

    for field, term_list in [("airline", AIRLINE_TERMS), ("service", SERVICE_TERMS), ("fare_class", FARE_TERMS)]:
        for term, canon in term_list:
            if re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', q_low):
                entities[field] = canon
                break
    return entities

# ==============================================================================
# 4 RETRIEVAL ARCHITECTURES (C4 ABLATION & BASELINE COMPARISON)
# ==============================================================================
def retrieve_flat_rag(query_text, top_k=3):
    t0 = time.perf_counter()
    sims = cosine_similarity(flat_vectorizer.transform([query_text]), flat_matrix)[0]
    top_idx = np.argsort(sims)[::-1][:top_k]
    return [policies[i] for i in top_idx], (time.perf_counter() - t0) * 1000

def retrieve_wiki_flat_rag(query_text, top_k=3):
    t0 = time.perf_counter()
    sims = cosine_similarity(sem_vectorizer.transform([query_text]), sem_matrix)[0]
    top_idx = np.argsort(sims)[::-1][:top_k]
    return [policies[i] for i in top_idx], (time.perf_counter() - t0) * 1000

def retrieve_tree_only(query_text, top_k=3):
    t0 = time.perf_counter()
    ent = extract_entities(query_text)
    cands = [
        p for p in policies
        if (not ent["airline"] or p["airline"] == ent["airline"])
        and (not ent["service"] or p["service"] == ent["service"])
        and (p["valid_from"] <= ent["year"] <= p["valid_to"])
    ]
    return cands[:top_k], (time.perf_counter() - t0) * 1000

def retrieve_semantic_aware_rag(query_text, top_k=3):
    t0 = time.perf_counter()
    ent = extract_entities(query_text)
    cand_indices = [
        idx for idx, p in enumerate(policies)
        if (not ent["airline"] or p["airline"] == ent["airline"])
        and (not ent["service"] or p["service"] == ent["service"])
        and (not ent["fare_class"] or p["fare_class"] == ent["fare_class"])
        and (p["valid_from"] <= ent["year"] <= p["valid_to"])
    ]
    if not cand_indices:
        cand_indices = [idx for idx, p in enumerate(policies) if p["valid_from"] <= ent["year"] <= p["valid_to"]]

    expanded_query = query_text + " " + " ".join(v for v in ent.values() if isinstance(v, str))
    sims = cosine_similarity(sem_vectorizer.transform([expanded_query]), sem_matrix[cand_indices])[0]
    ranked = np.argsort(sims)[::-1][:top_k]
    return [policies[cand_indices[i]] for i in ranked], (time.perf_counter() - t0) * 1000

# ==============================================================================
# RUN EVALUATION
# ==============================================================================
methods = {
    "Standard Flat RAG (Baseline)": retrieve_flat_rag,
    "Wiki-Enriched Flat RAG (C2)": retrieve_wiki_flat_rag,
    "Semantic Tree Only (C1+C2)": retrieve_tree_only,
    "Proposed Semantic-aware RAG (C1+C2+C3)": retrieve_semantic_aware_rag
}

overall_rows, tier_rows = [], []
for m_name, fn in methods.items():
    p1_list, r3_list, mrr_list, lat_list = [], [], [], []
    cross_err, temp_err = 0, 0
    t_stats = defaultdict(lambda: {"p1": [], "r3": [], "mrr": []})

    for q in queries:
        docs, lat = fn(q["query"], top_k=3)
        lat_list.append(lat)
        ids = [d["id"] for d in docs]

        p1 = 1.0 if (ids and ids[0] == q["gt_id"]) else 0.0
        r3 = 1.0 if q["gt_id"] in ids else 0.0
        mrr = (1.0 / (ids.index(q["gt_id"]) + 1)) if q["gt_id"] in ids else 0.0

        p1_list.append(p1); r3_list.append(r3); mrr_list.append(mrr)
        t_stats[q["tier"]]["p1"].append(p1)
        t_stats[q["tier"]]["r3"].append(r3)
        t_stats[q["tier"]]["mrr"].append(mrr)

        if not docs or docs[0]["airline"] != q["gt_airline"]:
            cross_err += 1
        if not docs or not (docs[0]["valid_from"] <= q["ref_year"] <= docs[0]["valid_to"]):
            temp_err += 1

    overall_rows.append({
        "Method": m_name,
        "Precision@1": round(float(np.mean(p1_list)), 4),
        "Recall@3": round(float(np.mean(r3_list)), 4),
        "MRR": round(float(np.mean(mrr_list)), 4),
        "Cross-Airline Err (%)": round(100.0 * cross_err / len(queries), 2),
        "Temporal Err (%)": round(100.0 * temp_err / len(queries), 2),
        "Avg Latency (ms)": round(float(np.mean(lat_list)), 3)
    })
    for t_name, st in t_stats.items():
        tier_rows.append({
            "Method": m_name, "Tier": t_name,
            "Precision@1": round(float(np.mean(st["p1"])), 4),
            "Recall@3": round(float(np.mean(st["r3"])), 4),
            "MRR": round(float(np.mean(st["mrr"])), 4)
        })

df_overall = pd.DataFrame(overall_rows)
df_tiers = pd.DataFrame(tier_rows)
df_overall.to_csv("experiment_overall_results.csv", index=False)
df_tiers.to_csv("experiment_tier_results.csv", index=False)

print("=== OVERALL EXPERIMENTAL RESULTS (N = 180 Queries, 120 Policy Nodes) ===")
print(df_overall.to_string(index=False))
print("\n=== MRR BREAKDOWN BY QUERY DIFFICULTY TIER ===")
print(df_tiers.pivot(index="Method", columns="Tier", values="MRR").to_string())
