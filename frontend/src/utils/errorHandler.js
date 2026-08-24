/**
 * Safely extracts user-friendly error messages from Axios / FastAPI errors.
 * Handles network failures, validation arrays (422), detail strings, and unknown errors.
 */
export function extractErrorMessage(err, defaultMsg = 'An unexpected error occurred.') {
  if (!err) return defaultMsg;

  // 1. Network / Connection errors (Backend offline or unreachable)
  if (!err.response) {
    if (err.message && err.message.toLowerCase().includes('network error')) {
      return 'Cannot connect to backend server. Please verify the backend is running on http://localhost:8000.';
    }
    return err.message || 'Cannot reach the server. Please check your network or server status.';
  }

  const data = err.response.data;
  if (!data) {
    return `Server responded with error status ${err.response.status}.`;
  }

  // 2. FastAPI "detail" property
  const detail = data.detail || data.message || data.error;

  if (typeof detail === 'string') {
    return detail;
  }

  // 3. FastAPI Pydantic 422 validation errors (Array of objects)
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (typeof item === 'string') return item;
        const field = item.loc ? item.loc[item.loc.length - 1] : '';
        const msg = item.msg || 'Invalid field';
        return field ? `${field}: ${msg}` : msg;
      })
      .join('; ');
  }

  // 4. Object error
  if (typeof detail === 'object' && detail !== null) {
    return detail.msg || detail.message || JSON.stringify(detail);
  }

  return defaultMsg;
}
