package app.rohini.v2.data.api

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.KSerializer
import kotlinx.serialization.builtins.ListSerializer
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okio.BufferedSink
import okio.source
import java.io.IOException
import java.io.InputStream
import java.util.concurrent.TimeUnit

/** A local file to upload. `open` is called each time the body is written (so a retry can re-read it). */
class UploadFile(val name: String, val mime: String, val sizeBytes: Long, val open: () -> InputStream)

/** Every endpoint of API contract v1. All functions throw [ApiException] with a typed [AppError]. */
interface RohiniApi {
    suspend fun health(): Health
    suspend fun createCase(language: String): Case
    suspend fun listCases(): List<Case>
    suspend fun getCase(id: String): Case
    suspend fun deleteCase(id: String)
    suspend fun uploadDocument(caseId: String, file: UploadFile): Document
    /** Contract v1.1: files of a case with their reading status (used to poll and to restore the upload screen). */
    suspend fun documents(caseId: String): List<Document>
    suspend fun deleteDocument(caseId: String, docId: String)
    suspend fun analyze(caseId: String, goalText: String?): RunId
    suspend fun status(caseId: String): Status
    suspend fun facts(caseId: String): List<Fact>
    suspend fun patchFact(caseId: String, factId: String, patch: FactPatch): RecordVersion
    suspend fun questions(caseId: String): List<Question>
    suspend fun submitAnswers(caseId: String, answers: List<AnswerItem>)
    suspend fun result(caseId: String): Result
    suspend fun retry(caseId: String)
    suspend fun chat(caseId: String, message: String): ChatReply
    suspend fun createShare(caseId: String): ShareInfo
    suspend fun revokeShare(caseId: String, token: String)
    suspend fun sharedResult(token: String): Result
}

/** Supplies the Supabase access token. `refresh` is called once after a 401; null means "signed out". */
interface TokenSource {
    suspend fun accessToken(): String?
    suspend fun refresh(): String?
    fun onSessionExpired()
}

fun defaultHttpClient(): OkHttpClient = OkHttpClient.Builder()
    .connectTimeout(15, TimeUnit.SECONDS)
    .readTimeout(60, TimeUnit.SECONDS)
    .writeTimeout(120, TimeUnit.SECONDS)
    .callTimeout(180, TimeUnit.SECONDS)
    .build()

class HttpRohiniApi(
    baseUrl: String,
    private val tokens: TokenSource,
    private val client: OkHttpClient = defaultHttpClient(),
    /** Debug builds only: allow http:// (local test backend). Release builds must use https. */
    allowCleartext: Boolean = false,
) : RohiniApi {
    /** `baseUrl` is the server root; `/v1` is appended unless already present. */
    private val root = baseUrl.trimEnd('/').let { if (it.endsWith("/v1")) it else "$it/v1" }

    private val usable: Boolean = root.startsWith("https://") || (allowCleartext && root.startsWith("http://"))

    /** A missing or non-https base URL (release) fails every call with a typed error instead of crashing or sending cleartext. */
    private fun url(path: String): HttpUrl {
        if (!usable) throw ApiException(AppError(ErrorCode.UNKNOWN))
        return try { ("$root$path").toHttpUrl() } catch (e: IllegalArgumentException) { throw ApiException(AppError(ErrorCode.UNKNOWN), e) }
    }

    private val jsonType = "application/json; charset=utf-8".toMediaType()

    private fun jsonBody(s: String) = s.toRequestBody(jsonType)

    // ---- transport ----
    private suspend fun execute(build: (token: String?) -> Request, auth: Boolean): Response {
        var token = if (auth) tokens.accessToken() else null
        if (auth && token == null) {
            tokens.onSessionExpired()
            throw ApiException(AppError(ErrorCode.UNAUTHORIZED, 401))
        }
        var resp = send(build(token))
        if (auth && resp.code == 401) {
            resp.close()
            token = tokens.refresh()
            if (token == null) {
                tokens.onSessionExpired()
                throw ApiException(AppError(ErrorCode.UNAUTHORIZED, 401))
            }
            resp = send(build(token))
            if (resp.code == 401) {
                resp.close()
                tokens.onSessionExpired()
                throw ApiException(AppError(ErrorCode.UNAUTHORIZED, 401))
            }
        }
        return resp
    }

    private suspend fun send(request: Request): Response = client.await(request)

    private fun Request.Builder.withAuth(token: String?): Request.Builder =
        if (token != null) header("Authorization", "Bearer $token") else this

    /** Reads the body on the IO dispatcher: the caller's coroutine usually runs on Main, and a socket read there throws
     *  NetworkOnMainThreadException on a real device (found on an emulator; JVM tests cannot see it). */
    private suspend fun checked(resp: Response): String = withContext(Dispatchers.IO) { checkedBlocking(resp) }

    private fun checkedBlocking(resp: Response): String {
        resp.use {
            val text = try { it.body?.string().orEmpty() } catch (e: IOException) {
                val code = if (e is java.net.SocketTimeoutException || e is java.io.InterruptedIOException) ErrorCode.TIMEOUT else ErrorCode.NO_NETWORK
                throw ApiException(AppError(code), e)
            }
            if (!it.isSuccessful) {
                val ra = it.header("Retry-After")?.toIntOrNull()
                throw ApiException(mapHttpError(it.code, text, ra))
            }
            return text
        }
    }

    private suspend fun <T> getJson(path: String, ser: KSerializer<T>, auth: Boolean = true): T {
        val resp = execute({ Request.Builder().url(url(path)).get().withAuth(it).build() }, auth)
        return decode(checked(resp), ser)
    }

    private suspend fun <T> sendJson(method: String, path: String, body: String?, ser: KSerializer<T>): T {
        val resp = execute({
            Request.Builder().url(url(path)).method(method, body?.let(::jsonBody) ?: "".toRequestBody(null)).withAuth(it).build()
        }, true)
        return decode(checked(resp), ser)
    }

    private suspend fun sendNoContent(method: String, path: String, body: String?) {
        val resp = execute({
            val rb = if (method == "DELETE" && body == null) null else (body?.let(::jsonBody) ?: "".toRequestBody(null))
            Request.Builder().url(url(path)).method(method, rb).withAuth(it).build()
        }, true)
        checked(resp)
    }

    private fun <T> decode(text: String, ser: KSerializer<T>): T = try {
        ApiJson.decodeFromString(ser, text)
    } catch (e: Exception) {
        throw ApiException(AppError(ErrorCode.UNKNOWN), e)
    }

    // ---- endpoints ----
    override suspend fun health(): Health = getJson("/health", Health.serializer(), auth = false)

    override suspend fun createCase(language: String): Case =
        sendJson("POST", "/cases", ApiJson.encodeToString(CreateCaseRequest.serializer(), CreateCaseRequest(language)), Case.serializer())

    override suspend fun listCases(): List<Case> = getJson("/cases", ListSerializer(Case.serializer()))

    override suspend fun getCase(id: String): Case = getJson("/cases/$id", Case.serializer())

    override suspend fun deleteCase(id: String) = sendNoContent("DELETE", "/cases/$id", null)

    override suspend fun uploadDocument(caseId: String, file: UploadFile): Document {
        val resp = execute({ token ->
            val fileBody = object : RequestBody() {
                override fun contentType() = file.mime.toMediaType()
                override fun contentLength() = file.sizeBytes
                override fun writeTo(sink: BufferedSink) {
                    file.open().use { sink.writeAll(it.source()) }
                }
            }
            val multipart = MultipartBody.Builder().setType(MultipartBody.FORM)
                .addFormDataPart("file", file.name, fileBody).build()
            Request.Builder().url(url("/cases/$caseId/documents")).post(multipart).withAuth(token).build()
        }, true)
        return decode(checked(resp), Document.serializer())
    }

    override suspend fun documents(caseId: String): List<Document> =
        getJson("/cases/$caseId/documents", ListSerializer(Document.serializer()))

    override suspend fun deleteDocument(caseId: String, docId: String) =
        sendNoContent("DELETE", "/cases/$caseId/documents/$docId", null)

    override suspend fun analyze(caseId: String, goalText: String?): RunId =
        sendJson("POST", "/cases/$caseId/analyze", ApiJson.encodeToString(AnalyzeRequest.serializer(), AnalyzeRequest(goalText?.takeIf { it.isNotBlank() })), RunId.serializer())

    override suspend fun status(caseId: String): Status = getJson("/cases/$caseId/status", Status.serializer())

    override suspend fun facts(caseId: String): List<Fact> = getJson("/cases/$caseId/facts", ListSerializer(Fact.serializer()))

    override suspend fun patchFact(caseId: String, factId: String, patch: FactPatch): RecordVersion =
        sendJson("PATCH", "/cases/$caseId/facts/$factId", ApiJson.encodeToString(FactPatch.serializer(), patch), RecordVersion.serializer())

    override suspend fun questions(caseId: String): List<Question> =
        getJson("/cases/$caseId/questions", ListSerializer(Question.serializer()))

    override suspend fun submitAnswers(caseId: String, answers: List<AnswerItem>) =
        sendNoContent("POST", "/cases/$caseId/answers", ApiJson.encodeToString(AnswersRequest.serializer(), AnswersRequest(answers)))

    override suspend fun result(caseId: String): Result = getJson("/cases/$caseId/result", Result.serializer())

    override suspend fun retry(caseId: String) = sendNoContent("POST", "/cases/$caseId/retry", "{}")

    override suspend fun chat(caseId: String, message: String): ChatReply =
        sendJson("POST", "/cases/$caseId/chat", ApiJson.encodeToString(ChatRequest.serializer(), ChatRequest(message)), ChatReply.serializer())

    override suspend fun createShare(caseId: String): ShareInfo =
        sendJson("POST", "/cases/$caseId/share", "{}", ShareInfo.serializer()).let { it.copy(url = absoluteUrl(it.url)) }

    /** The backend may return a path ("/v1/share/<token>"); a link someone else opens must be absolute. */
    private fun absoluteUrl(u: String): String =
        if (u.startsWith("/")) root.toHttpUrl().let { "${it.scheme}://${it.host}${if (it.port != HttpUrl.defaultPort(it.scheme)) ":${it.port}" else ""}$u" } else u

    override suspend fun revokeShare(caseId: String, token: String) =
        sendNoContent("DELETE", "/cases/$caseId/share/$token", null)

    override suspend fun sharedResult(token: String): Result =
        getJson("/share/$token", Result.serializer(), auth = false)
}
