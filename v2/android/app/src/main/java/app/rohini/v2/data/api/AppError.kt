package app.rohini.v2.data.api

/** Typed error codes: the contract codes plus client-side ones. Never shown as codes; UI maps to `err_*` strings. */
enum class ErrorCode(val wire: String) {
    UNAUTHORIZED("unauthorized"),
    FORBIDDEN_NOT_FOUND("forbidden_not_found"),
    FILE_TOO_LARGE("file_too_large"),
    TOO_MANY_FILES("too_many_files"),
    UNSUPPORTED_TYPE("unsupported_type"),
    UNSAFE_FILE("unsafe_file"),
    NOT_SYNTHETIC("not_synthetic"),
    BUDGET_EXHAUSTED("budget_exhausted"),
    RATE_LIMITED("rate_limited"),
    CASE_NOT_READY("case_not_ready"),
    RUN_FAILED("run_failed"),
    VALIDATION("validation"),
    NO_NETWORK("no_network"),
    TIMEOUT("timeout"),
    UNKNOWN("unknown");

    companion object {
        fun fromWire(s: String?): ErrorCode? = entries.firstOrNull { it.wire == s }
    }
}

data class AppError(
    val code: ErrorCode,
    val http: Int? = null,
    val retryAfterS: Int? = null,
) {
    /** True when the failure is "could not reach the server" (so a cached copy may be shown). */
    val isConnectivity: Boolean get() = code == ErrorCode.NO_NETWORK || code == ErrorCode.TIMEOUT
}

class ApiException(val error: AppError, cause: Throwable? = null) :
    Exception("api error: ${error.code.wire} http=${error.http}", cause)

/** Maps an HTTP failure to a typed error. Body is the raw JSON text (may be empty or not JSON). */
fun mapHttpError(status: Int, body: String?, retryAfterHeader: Int? = null): AppError {
    val parsed = try {
        if (body.isNullOrBlank()) null else ApiJson.decodeFromString(ErrorEnvelope.serializer(), body).error
    } catch (e: Exception) {
        null
    }
    val fromBody = ErrorCode.fromWire(parsed?.code)
    val code = fromBody ?: when {
        status == 401 -> ErrorCode.UNAUTHORIZED
        status == 403 || status == 404 -> ErrorCode.FORBIDDEN_NOT_FOUND
        status == 409 -> ErrorCode.CASE_NOT_READY
        status == 413 -> ErrorCode.FILE_TOO_LARGE
        status == 415 -> ErrorCode.UNSUPPORTED_TYPE
        status == 422 || status == 400 -> ErrorCode.VALIDATION
        status == 429 -> ErrorCode.RATE_LIMITED
        status == 408 || status == 504 -> ErrorCode.TIMEOUT
        else -> ErrorCode.UNKNOWN
    }
    return AppError(code, status, parsed?.retryAfterS ?: retryAfterHeader)
}
