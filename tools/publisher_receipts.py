"""Read publisher receipts without treating a duplicate skip as a fresh upload."""
import json
import re

def publisher_result(proc, accept_processing=False):
    if proc.returncode != 0 and not accept_processing:
        return {}
    text = proc.stdout or ''
    index = text.rfind('{')
    while index >= 0:
        try:
            item = json.loads(text[index:].strip())
            if isinstance(item, dict):
                if proc.returncode == 0 or (accept_processing and is_processing_receipt(item)):
                    return item
                return {}
        except json.JSONDecodeError:
            pass
        index = text.rfind('{', 0, index)
    return {}

def is_existing(result):
    return bool(result.get('duplicate_blocked') or result.get('skipped'))

def receipt_time(result, now):
    if not is_existing(result):
        return now
    match = re.search(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}', str(result.get('reason') or ''))
    return match.group(0) if match else None


def is_processing_receipt(result):
    """Uploaded is not public: reserve the existing upload, never call it failure."""
    return (isinstance(result,dict) and result.get('upload_complete') is True
            and result.get('publish_requested') is True
            and bool(result.get('video_url'))
            and (result.get('pending') is True or result.get('status')=='processing'))
