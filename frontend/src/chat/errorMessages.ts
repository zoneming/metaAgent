type NormalizedError = {
  code?: string | null;
  retryAfterSec?: number | null;
};

const GENERIC_ERROR_MESSAGE = "Something went wrong. Please try again.";

export function getErrorMessage(error: NormalizedError): string {
  if (error.code === "rate_limited") {
    if (typeof error.retryAfterSec === "number" && Number.isFinite(error.retryAfterSec)) {
      return `You're sending messages too quickly. Please wait ${error.retryAfterSec} seconds and try again.`;
    }
    return "You're sending messages too quickly. Please wait a moment and try again.";
  }

  if (error.code === "validation_failed") {
    return "Please check your message and try again.";
  }

  if (error.code === "upstream_unavailable" || error.code === "transport_error") {
    return "The service is temporarily unavailable. Please retry shortly.";
  }

  return GENERIC_ERROR_MESSAGE;
}
