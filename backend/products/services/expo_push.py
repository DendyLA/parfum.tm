import logging

import requests
from django.utils import timezone
from django.utils.html import strip_tags

from products.models import MobilePushToken, PushCampaign

logger = logging.getLogger(__name__)

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
EXPO_CHUNK_SIZE = 100


def chunked(items, size):
	for index in range(0, len(items), size):
		yield items[index:index + size]


def build_push_message(token, title, body, promotion_id=None):
	data = {
		"type": "promotion" if promotion_id else "push",
		"promotionId": promotion_id,
	}
	if promotion_id:
		data["url"] = f"/promotion?id={promotion_id}"

	return {
		"to": token,
		"sound": "default",
		"title": title,
		"body": body,
		"data": data,
	}


def send_expo_push_messages(messages):
	success_count = 0
	failure_count = 0
	errors = []

	for message_chunk in chunked(messages, EXPO_CHUNK_SIZE):
		try:
			response = requests.post(
				EXPO_PUSH_URL,
				json=message_chunk,
				headers={"Accept": "application/json", "Content-Type": "application/json"},
				timeout=15,
			)
			response.raise_for_status()
			payload = response.json()
		except requests.RequestException as error:
			logger.exception("Expo push request failed")
			failure_count += len(message_chunk)
			errors.append(str(error))
			continue
		except ValueError as error:
			logger.exception("Expo push response is not JSON")
			failure_count += len(message_chunk)
			errors.append(str(error))
			continue

		results = payload.get("data", [])
		if not isinstance(results, list):
			failure_count += len(message_chunk)
			errors.append("Unexpected Expo response format.")
			continue

		for index, result in enumerate(results):
			status = result.get("status")
			if status == "ok":
				success_count += 1
				continue

			failure_count += 1
			error_detail = result.get("message") or result.get("details") or "Unknown Expo error"
			errors.append(str(error_detail))

			details = result.get("details") or {}
			if details.get("error") == "DeviceNotRegistered":
				token = message_chunk[index].get("to")
				MobilePushToken.objects.filter(token=token).update(is_active=False)

	return {
		"success_count": success_count,
		"failure_count": failure_count,
		"errors": errors[:20],
	}


def send_campaign(campaign):
	if (
		campaign.promotion_id
		and "category=" not in campaign.promotion.get_link()
		and not campaign.promotion.products.exists()
	):
		campaign.total_tokens = 0
		campaign.success_count = 0
		campaign.failure_count = 0
		campaign.status = PushCampaign.STATUS_FAILED
		campaign.error_message = (
			"Promotion push was not sent because this promotion has no target category/link. "
			"Create a Push campaign without promotion for a simple text-only notification."
		)
		campaign.sent_at = timezone.now()
		campaign.save(update_fields=(
			"total_tokens",
			"success_count",
			"failure_count",
			"status",
			"error_message",
			"sent_at",
		))
		return campaign

	tokens = list(
		MobilePushToken.objects.filter(
			provider=MobilePushToken.PROVIDER_EXPO,
			is_active=True,
		).values_list("token", flat=True)
	)

	campaign.total_tokens = len(tokens)
	campaign.status = PushCampaign.STATUS_PENDING
	campaign.error_message = ""
	campaign.save(update_fields=("total_tokens", "status", "error_message"))

	if not tokens:
		campaign.status = PushCampaign.STATUS_FAILED
		campaign.error_message = "No active Expo push tokens."
		campaign.sent_at = timezone.now()
		campaign.save(update_fields=("status", "error_message", "sent_at"))
		return campaign

	messages = [
		build_push_message(
			token,
			campaign.title,
			campaign.body,
			promotion_id=campaign.promotion_id,
		)
		for token in tokens
	]
	result = send_expo_push_messages(messages)

	campaign.success_count = result["success_count"]
	campaign.failure_count = result["failure_count"]
	if campaign.failure_count and campaign.success_count:
		campaign.status = PushCampaign.STATUS_PARTIAL
	elif campaign.failure_count:
		campaign.status = PushCampaign.STATUS_FAILED
	else:
		campaign.status = PushCampaign.STATUS_SENT
	campaign.error_message = "\n".join(result["errors"])
	campaign.sent_at = timezone.now()
	campaign.save(update_fields=(
		"success_count",
		"failure_count",
		"status",
		"error_message",
		"sent_at",
	))
	return campaign


def send_mobile_push(title, body, promotion=None):
	title = title or "Parfum TM"
	body = strip_tags(body or title).strip() or title

	campaign = PushCampaign.objects.create(
		promotion=promotion,
		title=title,
		body=body,
	)
	return send_campaign(campaign)


def send_promotion_push(promotion, title=None, body=None):
	title = title or promotion.safe_translation_getter("title", any_language=True) or "Parfum TM"
	body = body or promotion.safe_translation_getter("description", any_language=True) or title
	body = strip_tags(body).strip() or title
	return send_mobile_push(title, body, promotion=promotion)
