import asyncio

from app.ai.provider import ProviderError
from app.ranking.business import rank


async def discover(context, providers, web_search=None, geocoder=None):
    task = context.task
    location = context.location.current
    rows = []
    if not task.business_category and task.required_service:
        status = "Map discovery does not cover that service yet."
    elif not task.business_category:
        status = "Which service do you need? I can look for repair shops, pharmacies, cafés, bakeries, plumbers or electricians."
    elif not location or not location.confirmed or not location.coordinates or context.location.pending:
        status = "Please confirm a mapped location or share approximate GPS so I can search nearby."
    elif not providers and not (web_search and geocoder):
        status = "Business discovery is unavailable. No map provider is configured."
    else:
        errors = []
        for provider in providers:
            try:
                rows.extend(await provider.search(task.business_category, location.coordinates, context.location.radius_km))
            except ProviderError as exc:
                errors.append(str(exc))
        if web_search and geocoder and len(rows)<3:
            try:
                rows.extend(await web_search.candidates(task,location,context.location.radius_km,geocoder))
            except ProviderError as exc:
                errors.append(str(exc))
        if web_search and rows:
            try:
                await web_search.enrich(rows, task, location)
            except ProviderError as exc:
                errors.append(str(exc))
        rows = rank(rows, task)
        status = "No matching mapped businesses were found within the selected radius."
        if rows:
            status = "Mapped options include " + ", ".join(row.name for row in rows[:3]) + "."
            if task.product_or_device:
                status += " Device-specific service needs confirmation."
            if task.budget_inr is not None and any(row.price_inr is None for row in rows[:3]):
                status += " Prices need confirmation."
            if task.urgency or task.availability_requirement:
                status += " Contact the business to confirm availability."
        if errors:
            status = (status + " " if rows else "") + " ".join(errors)
    if asyncio.current_task().cancelling():
        raise asyncio.CancelledError
    context.publish(rows)
    context.visible_count = 3
    context.business_status = status
    return status
