from app.location.distance import straight_line_km


def same_place(a, b):
    if a.business_id == b.business_id:
        return True
    if a.name.casefold() != b.name.casefold() or a.category != b.category:
        return False
    if not a.coordinates or not b.coordinates or straight_line_km(a.coordinates, b.coordinates) > 0.05:
        return False
    if a.business_id.startswith("place:") or b.business_id.startswith("place:"):
        if straight_line_km(a.coordinates, b.coordinates) <= 0.01:
            return True
    return bool((a.phone and a.phone == b.phone) or (a.address and b.address and
                a.address.casefold() == b.address.casefold()))


def merge(rows):
    merged = []
    for row in sorted(rows, key=lambda r: r.business_id):
        prior = next((item for item in merged if same_place(item, row)), None)
        if prior is None:
            merged.append(row.model_copy(deep=True))
            continue
        prior.sources = sorted(set(prior.sources + row.sources))
        for field, urls in row.field_sources.items():
            prior.field_sources[field] = sorted(set(prior.field_sources.get(field, []) + urls))
        for field in ("phone", "address", "website", "price_inr", "opening_hours", "rating", "review_count", "availability"):
            old, new = getattr(prior, field), getattr(row, field)
            if field in prior.conflicts or new is None:
                continue
            if old is not None and str(old).casefold() != str(new).casefold():
                prior.conflicts.append(field)
                setattr(prior, field, None)
            else:
                setattr(prior, field, new)
        if prior.retrieved_at and row.retrieved_at:
            prior.retrieved_at = min(prior.retrieved_at, row.retrieved_at)
    return merged


def rank(rows, task):
    rows = [r for r in merge(rows) if r.category == task.business_category
            and not (task.budget_inr is not None and r.price_inr is not None and r.price_inr > task.budget_inr)]
    # Compare optional attributes only where the entire comparison set has evidence.
    criteria = []
    if task.availability_requirement or task.urgency:
        criteria.extend([("availability", lambda v: int(v != "confirmed"), "Confirmed availability first"),
                         ("opening_hours", lambda v: int(v != "24/7"), "Published 24/7 hours first")])
    if task.budget_inr is not None:
        criteria.append(("price_inr", float, "Lower published price first"))
    if task.quality_preferences:
        criteria.extend([("rating", lambda v: -v, "Higher rating first"),
                         ("review_count", lambda v: -v, "More published reviews first")])
    criteria.extend([("distance_km", float, "Shorter straight-line distance first"),
                     ("reliability", lambda v: -v, "Higher source reliability first"),
                     ("updated_at", lambda v: -v.timestamp(), "More recently updated map record first")])
    usable = [(field, key, reason) for field, key, reason in criteria if rows and
              all(getattr(row, field) is not None for row in rows)]
    for row in rows:
        row.ranking_reasons = ["Mapped service category matches"] + [reason for _, _, reason in usable]
    return sorted(rows, key=lambda row: (*[key(getattr(row, field)) for field, key, _ in usable], row.business_id))[:30]
