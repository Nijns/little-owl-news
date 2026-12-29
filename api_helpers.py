
import time
import requests


MAX_RETRIES = 3
RETRY_DELAYS = [5, 15, 30]

RETRYABLE_STATUS_CODES = (429, 500, 502, 503, 504)


def call_api_with_retries(api_url, payload, headers, timeout=120):
    """
    Send an API request, retrying temporary failures.

    Retries:
    - Rate limits (429)
    - Temporary server errors (500, 502, 503, 504)
    - Connection errors
    - Timeouts
    """

    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.post(
                api_url,
                headers=headers,
                json=payload,
                timeout=timeout
            )

            if response.status_code in RETRYABLE_STATUS_CODES:
                if attempt < MAX_RETRIES:
                    delay = RETRY_DELAYS[attempt]
                    print(
                        f"Temporary API error "
                        f"({response.status_code}). "
                        f"Retrying in {delay} seconds..."
                    )
                    time.sleep(delay)
                    continue

            response.raise_for_status()
            return response

        except (
            requests.ConnectionError,
            requests.Timeout,
            requests.exceptions.ChunkedEncodingError
        ) as error:
            if attempt < MAX_RETRIES:
                delay = RETRY_DELAYS[attempt]
                print(
                    f"Connection problem: {error}. "
                    f"Retrying in {delay} seconds..."
                )
                time.sleep(delay)
                continue

            raise

    raise RuntimeError("API request failed after all retries.")

