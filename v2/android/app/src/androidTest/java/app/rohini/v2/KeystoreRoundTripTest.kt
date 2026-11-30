package app.rohini.v2

import androidx.test.platform.app.InstrumentationRegistry
import app.rohini.v2.data.crypto.AesGcmAead
import app.rohini.v2.data.crypto.KeystoreKey
import app.rohini.v2.data.crypto.SecureCache
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * Real Android Keystore round trip. NOT RUN in this wave (no emulator or device). It exists so the B-H1 class of bug
 * (caller-provided IV rejected by the Keystore) is caught on the first device run: ./gradlew connectedDebugAndroidTest
 */
class KeystoreRoundTripTest {
    private val dir = File(InstrumentationRegistry.getInstrumentation().targetContext.cacheDir, "ks-test")

    @After fun cleanUp() { dir.deleteRecursively(); KeystoreKey.delete() }

    @Test fun encryptDecrypt_withKeystoreKey() {
        val aead = AesGcmAead({ KeystoreKey.get() })
        val blob = aead.encrypt("patient text".toByteArray())
        assertEquals("patient text", String(aead.decrypt(blob)))
    }

    @Test fun secureCache_writeReadClear() {
        val c = SecureCache(dir, AesGcmAead({ KeystoreKey.get() })) { KeystoreKey.delete() }
        assertTrue(c.putString("session", "token"))
        assertEquals("token", c.getString("session"))
        c.clearAll()
        assertNull(c.getString("session"))
    }

    @Test fun deletedKey_readsAsMissing_andNextWriteWorks() {
        val c = SecureCache(dir, AesGcmAead({ KeystoreKey.get() })) { KeystoreKey.delete() }
        assertTrue(c.putString("a", "1"))
        KeystoreKey.delete() // simulates an invalidated key
        assertNull(c.getString("a"))
        assertTrue(c.isEmpty())
        assertTrue(c.putString("b", "2"))
        assertEquals("2", c.getString("b"))
    }
}
