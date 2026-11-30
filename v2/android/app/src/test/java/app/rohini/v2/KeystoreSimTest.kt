package app.rohini.v2

import app.rohini.v2.data.crypto.AesGcmAead
import app.rohini.v2.data.crypto.CryptoException
import app.rohini.v2.data.crypto.SecureCache
import org.junit.Assert.*
import org.junit.Test
import java.nio.file.Files
import java.security.AlgorithmParameters
import java.security.InvalidAlgorithmParameterException
import java.security.Key
import java.security.Provider
import java.security.SecureRandom
import java.security.spec.AlgorithmParameterSpec
import javax.crypto.Cipher
import javax.crypto.CipherSpi
import javax.crypto.spec.GCMParameterSpec

/**
 * Simulates the Android Keystore rule that broke the first version: for a key with randomized encryption required
 * (the default), the caller must NOT supply an IV/nonce when encrypting ("Caller-provided IV not permitted").
 * The provider generates the IV; read it with cipher.iv. Decrypt takes the IV as a normal GCMParameterSpec.
 */
class KeystoreLikeProvider : Provider("KeystoreLike", 1.0, "test double for AndroidKeyStore GCM rules") {
    init { put("Cipher.AES/GCM/NoPadding", KeystoreLikeSpi::class.java.name) }
}

class KeystoreLikeSpi : CipherSpi() {
    private val real = Cipher.getInstance("AES/GCM/NoPadding")
    private var iv: ByteArray? = null

    override fun engineSetMode(mode: String?) {}
    override fun engineSetPadding(padding: String?) {}
    override fun engineGetBlockSize() = real.blockSize
    override fun engineGetOutputSize(inputLen: Int) = real.getOutputSize(inputLen)
    override fun engineGetIV(): ByteArray? = iv
    override fun engineGetParameters(): AlgorithmParameters? = null

    override fun engineInit(opmode: Int, key: Key, random: SecureRandom?) {
        if (opmode == Cipher.ENCRYPT_MODE) {
            val n = ByteArray(12).also { SecureRandom().nextBytes(it) }
            iv = n
            real.init(opmode, key, GCMParameterSpec(128, n))
        } else throw InvalidAlgorithmParameterException("IV required for decrypt")
    }

    override fun engineInit(opmode: Int, key: Key, params: AlgorithmParameterSpec?, random: SecureRandom?) {
        if (opmode == Cipher.ENCRYPT_MODE) throw InvalidAlgorithmParameterException("Caller-provided IV not permitted")
        iv = (params as GCMParameterSpec).iv
        real.init(opmode, key, params)
    }

    override fun engineInit(opmode: Int, key: Key, params: AlgorithmParameters?, random: SecureRandom?) = throw UnsupportedOperationException()
    override fun engineUpdate(input: ByteArray, off: Int, len: Int): ByteArray? = real.update(input, off, len)
    override fun engineUpdate(input: ByteArray, off: Int, len: Int, output: ByteArray, outOff: Int) = real.update(input, off, len, output, outOff)
    override fun engineDoFinal(input: ByteArray?, off: Int, len: Int): ByteArray = real.doFinal(input ?: ByteArray(0), off, len)
    override fun engineDoFinal(input: ByteArray?, off: Int, len: Int, output: ByteArray, outOff: Int) = real.doFinal(input ?: ByteArray(0), off, len, output, outOff)
    override fun engineUpdateAAD(src: ByteArray, off: Int, len: Int) = real.updateAAD(src, off, len)
}

class KeystoreSimTest {
    private val provider = KeystoreLikeProvider()

    @Test fun sanity_theSimulatorRejectsCallerIv() {
        val c = Cipher.getInstance("AES/GCM/NoPadding", provider)
        assertThrows(InvalidAlgorithmParameterException::class.java) {
            c.init(Cipher.ENCRYPT_MODE, AesGcmAead.randomKey(), GCMParameterSpec(128, ByteArray(12)))
        }
    }

    @Test fun encrypt_neverSuppliesOwnIv_andRoundTrips() {
        val key = AesGcmAead.randomKey()
        val a = AesGcmAead({ key }, provider)
        val blob = a.encrypt("secret session".toByteArray())
        assertEquals("secret session", String(a.decrypt(blob)))
        assertNotEquals(blob.toList(), a.encrypt("secret session".toByteArray()).toList()) // provider-chosen IV differs
    }

    @Test fun cache_writesThroughTheSimulatedKeystore() {
        val key = AesGcmAead.randomKey()
        val c = SecureCache(Files.createTempDirectory("ks").toFile(), AesGcmAead({ key }, provider))
        assertTrue(c.putString("session", "tok"))
        assertEquals("tok", c.getString("session"))
    }

    @Test fun keyFailureOnWrite_isNotStored_notThrown_andCacheCleared() {
        var failed = 0
        val dir = Files.createTempDirectory("ks").toFile()
        var broken = false
        val key = AesGcmAead.randomKey()
        val c = SecureCache(dir, AesGcmAead({ if (broken) throw java.security.UnrecoverableKeyException("invalidated") else key })) { failed++ }
        assertTrue(c.putString("a", "1"))
        broken = true
        assertFalse(c.putString("b", "2")) // typed failure, no plaintext fallback, no crash
        assertEquals(1, failed); assertTrue(c.isEmpty()) // everything cleared so a new key can be created
        assertEquals(0, dir.listFiles()!!.count { it.readText(Charsets.ISO_8859_1).contains("2") })
    }

    @Test fun keyInvalidatedOnRead_clearsCache_returnsNull_noCrash() {
        var failed = 0
        val dir = Files.createTempDirectory("ks").toFile()
        val k1 = AesGcmAead.randomKey(); var cur = k1
        val c = SecureCache(dir, AesGcmAead({ cur })) { failed++ }
        c.putString("a", "1"); c.putString("b", "2")
        cur = AesGcmAead.randomKey() // the old key is gone (e.g. lock screen removed)
        assertNull(c.getString("a"))
        assertEquals(1, failed); assertTrue(c.isEmpty())
    }

    @Test fun blobBoundToItsKeyName_swappedFilesDoNotDecrypt() {
        val dir = Files.createTempDirectory("ks").toFile()
        val c = SecureCache(dir, AesGcmAead(AesGcmAead.randomKey()))
        c.putString("case/1/result", "mine"); c.putString("case/2/result", "other")
        val files = dir.listFiles()!!.toList()
        assertEquals(2, files.size)
        val (f1, f2) = files
        val b1 = f1.readBytes(); f1.writeBytes(f2.readBytes()); f2.writeBytes(b1)
        assertNull(c.getString("case/1/result")) // wrong AAD
    }

    @Test fun decryptShortBlob_isCryptoException() {
        assertThrows(CryptoException::class.java) { AesGcmAead(AesGcmAead.randomKey()).decrypt(ByteArray(3)) }
    }
}
