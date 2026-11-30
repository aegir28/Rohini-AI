package app.rohini.v2

import app.rohini.v2.data.api.HttpRohiniApi
import app.rohini.v2.data.api.TokenSource
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.ResponseBody.Companion.asResponseBody
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okio.Buffer
import okio.ForwardingSource
import okio.buffer
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.concurrent.Executors

/**
 * Found on a real emulator: the response body was read on the caller's thread (Main in the app), which throws
 * NetworkOnMainThreadException. JVM tests never noticed because nothing enforces StrictMode here, so this test
 * records WHICH thread reads the body and requires it not to be the caller's thread.
 */
class BodyThreadTest {
    @Test fun responseBodyIsNeverReadOnTheCallersThread() {
        val server = MockWebServer().apply { enqueue(MockResponse().setBody("[]")); start() }
        val readOn = mutableListOf<String>()
        val client = OkHttpClient.Builder().addInterceptor { chain ->
            val r = chain.proceed(chain.request())
            val body = r.body!!
            val spy = object : ForwardingSource(body.source()) {
                override fun read(sink: Buffer, byteCount: Long): Long {
                    synchronized(readOn) { readOn += Thread.currentThread().name }
                    return super.read(sink, byteCount)
                }
            }
            r.newBuilder().body(spy.buffer().asResponseBody(body.contentType(), body.contentLength())).build()
        }.build()
        val tokens = object : TokenSource {
            override suspend fun accessToken() = "t"
            override suspend fun refresh(): String? = null
            override fun onSessionExpired() {}
        }
        val callerPool = Executors.newSingleThreadExecutor { Thread(it, "fake-main") }
        try {
            runBlocking(callerPool.asCoroutineDispatcher()) {
                HttpRohiniApi(server.url("/").toString(), tokens, client, allowCleartext = true).listCases()
            }
        } finally { callerPool.shutdown(); server.shutdown() }
        assertTrue("body was not read at all", readOn.isNotEmpty())
        assertTrue("body read on the caller thread: $readOn", readOn.none { it.startsWith("fake-main") })
    }
}
