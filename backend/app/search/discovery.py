import asyncio
from contextlib import nullcontext

from app.core.logging import logger
from app.ai.provider import ProviderError
from app.ranking.business import rank


async def discover(context, providers, web_search=None, geocoder=None, language='en-IN', *, stage=lambda name: nullcontext()):
    hindi = language in ('hi-IN','hinglish')
    task = context.task
    location = context.location.current
    rows = []
    if not task.business_category and task.required_service:
        status = "Map discovery does not cover that service yet."
    elif not task.business_category:
        status = "Which service do you need? I can look for repair shops, pharmacies, cafés, bakeries, plumbers or electricians."
    elif not location or not location.confirmed or not location.coordinates or context.location.pending:
        status = ("आप किस शहर, इलाके या लैंडमार्क के पास ढूँढ रहे हैं?" if hindi else
                  "What location should I search near? A city, locality or landmark works.")
    elif not providers and not (geocoder and (web_search or task.business_category == "hospital")):
        status = "Business discovery is unavailable. No map provider is configured."
    else:
        errors = []
        for provider in providers:
            try:
                async with stage("retry_source" if errors else "business_search"):
                    rows.extend(await provider.search(task.business_category, location.coordinates, context.location.radius_km))
            except ProviderError as exc:
                logger.info('business_lookup_failed provider=map code=%s',exc.code)
                errors.append(str(exc))
        if not rows and task.business_category == "hospital" and geocoder:
            try:
                async with stage("retry_source" if errors else "business_search"):
                    rows.extend(await geocoder.nearby_hospitals(location.coordinates, context.location.radius_km))
            except ProviderError as exc:
                logger.info("hospital_lookup_failed provider=nominatim code=%s",exc.code)
                errors.append(str(exc))
        if web_search and geocoder and len(rows)<3:
            try:
                async with stage("retry_source" if errors else "business_search"):
                    rows.extend(await web_search.candidates(task,location,context.location.radius_km,geocoder))
            except ProviderError as exc:
                logger.info('business_lookup_failed provider=tavily code=%s',exc.code)
                errors.append(str(exc))
        if web_search and rows:
            try:
                await web_search.enrich(rows, task, location, stage=stage)
            except ProviderError as exc:
                logger.info('business_lookup_failed provider=tavily code=%s',exc.code)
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
        if hindi and task.business_category == "hospital":
            status = ("नक्शे पर ये अस्पताल मिले: " + ", ".join(r.name for r in rows[:3]) + "।" if rows
                      else "इस दायरे में किसी अस्पताल की पुष्टि नहीं हो सकी।")
        if errors and hindi:
            status += " कुछ स्रोत अभी उपलब्ध नहीं हैं।"
        elif errors:
            status = (status + " " if rows else "") + " ".join(errors)
    if asyncio.current_task().cancelling():
        raise asyncio.CancelledError
    context.publish(rows)
    context.visible_count = 3
    context.business_status = status
    return status
