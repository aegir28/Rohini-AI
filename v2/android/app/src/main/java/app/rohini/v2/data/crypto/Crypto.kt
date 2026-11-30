package app.rohini.v2.data.crypto

import java.io.File
import java.security.KeyStore
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Authenticated encryption of byte arrays. Output of [encrypt] is self-contained (nonce + ciphertext + tag). */
interface Aead {
    /** [aad] is authenticated but not stored (the cache binds a blob to its key name). */
    fun encrypt(plain: ByteArray, aad: ByteArray = ByteArray(0)): ByteArray

    /** Throws [CryptoException] if the blob is damaged, was written with another key or other aad, or is too short. */
    fun decrypt(blob: ByteArray, aad: ByteArray = ByteArray(0)): ByteArray
}

class CryptoException(message: String, cause: Throwable? = null) : Exception(message, cause)

/**
 * AES-256-GCM. The caller NEVER supplies the nonce: Android Keystore keys refuse a caller-provided IV
 * ("Caller-provided IV not permitted"), so the cipher generates it and we read it back with `cipher.iv` and store
 * `iv + ciphertext`. The key comes from [keyProvider] (Android Keystore on device, any key in tests).
 */
class AesGcmAead(private val keyProvider: () -> SecretKey, private val provider: java.security.Provider? = null) : Aead {
    constructor(key: SecretKey) : this({ key })

    private fun newCipher(): Cipher =
        if (provider != null) Cipher.getInstance(TRANSFORM, provider) else Cipher.getInstance(TRANSFORM)

    override fun encrypt(plain: ByteArray, aad: ByteArray): ByteArray {
        try {
            val cipher = newCipher()
            cipher.init(Cipher.ENCRYPT_MODE, keyProvider()) // no IV parameter on purpose
            if (aad.isNotEmpty()) cipher.updateAAD(aad)
            val iv = cipher.iv ?: throw CryptoException("cipher gave no iv")
            if (iv.size != NONCE_BYTES) throw CryptoException("unexpected iv size")
            return iv + cipher.doFinal(plain)
        } catch (e: CryptoException) {
            throw e
        } catch (e: Exception) {
            throw CryptoException("encrypt failed", e)
        }
    }

    override fun decrypt(blob: ByteArray, aad: ByteArray): ByteArray {
        if (blob.size < NONCE_BYTES + TAG_BITS / 8) throw CryptoException("blob too short")
        try {
            val cipher = newCipher()
            cipher.init(Cipher.DECRYPT_MODE, keyProvider(), GCMParameterSpec(TAG_BITS, blob.copyOfRange(0, NONCE_BYTES)))
            if (aad.isNotEmpty()) cipher.updateAAD(aad)
            return cipher.doFinal(blob, NONCE_BYTES, blob.size - NONCE_BYTES)
        } catch (e: Exception) {
            throw CryptoException("decrypt failed", e)
        }
    }

    companion object {
        private const val TRANSFORM = "AES/GCM/NoPadding"
        private const val NONCE_BYTES = 12
        private const val TAG_BITS = 128

        fun randomKey(): SecretKey = KeyGenerator.getInstance("AES").apply { init(256) }.generateKey()
    }
}

/** Android Keystore key (non-exportable). Only usable on a device; JVM tests use [AesGcmAead.randomKey]. */
object KeystoreKey {
    private const val ALIAS = "rohini_v2_cache_key"

    fun get(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(ALIAS, null) as? SecretKey)?.let { return it }
        val spec = android.security.keystore.KeyGenParameterSpec.Builder(
            ALIAS,
            android.security.keystore.KeyProperties.PURPOSE_ENCRYPT or android.security.keystore.KeyProperties.PURPOSE_DECRYPT,
        )
            .setBlockModes(android.security.keystore.KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(android.security.keystore.KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build()
        return KeyGenerator.getInstance(android.security.keystore.KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
            .apply { init(spec) }.generateKey()
    }

    fun delete() {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        if (ks.containsAlias(ALIAS)) ks.deleteEntry(ALIAS)
    }
}

/**
 * Encrypted key -> bytes store backed by files in [dir]. File names are hashes of the key (no patient or case ids
 * in file names) and the key name is bound to the blob as AAD. A write that fails (for example the Keystore key was
 * invalidated) stores nothing, never falls back to plaintext, and never throws. Any read or write crypto failure wipes
 * the cache and calls [onKeyFailure] (the app deletes the Keystore key there so a fresh one is made on the next write).
 */
class SecureCache(private val dir: File, private val aead: Aead, private val onKeyFailure: () -> Unit = {}) {
    init { dir.mkdirs() }

    private fun file(key: String): File {
        val h = java.security.MessageDigest.getInstance("SHA-256").digest(key.toByteArray()).joinToString("") { "%02x".format(it) }
        return File(dir, "$h.bin")
    }

    private fun aad(key: String) = key.toByteArray(Charsets.UTF_8)

    @Synchronized
    private fun failure() {
        dir.listFiles()?.forEach { it.delete() }
        try { onKeyFailure() } catch (e: Exception) { /* nothing more to do */ }
    }

    /** True if stored. */
    @Synchronized
    fun putBytes(key: String, data: ByteArray): Boolean {
        val f = file(key)
        val tmp = File(dir, f.name + ".tmp")
        return try {
            tmp.writeBytes(aead.encrypt(data, aad(key)))
            if (!tmp.renameTo(f)) { f.delete(); tmp.renameTo(f) }
            true
        } catch (e: CryptoException) {
            tmp.delete(); failure(); false
        } catch (e: java.io.IOException) {
            tmp.delete(); false
        }
    }

    @Synchronized
    fun getBytes(key: String): ByteArray? {
        val f = file(key)
        if (!f.exists()) return null
        return try { aead.decrypt(f.readBytes(), aad(key)) } catch (e: Exception) { failure(); null }
    }

    fun putString(key: String, value: String): Boolean = putBytes(key, value.toByteArray(Charsets.UTF_8))
    fun getString(key: String): String? = getBytes(key)?.toString(Charsets.UTF_8)

    @Synchronized
    fun remove(key: String) { file(key).delete() }

    @Synchronized
    fun clearAll() { dir.listFiles()?.forEach { it.delete() } }

    fun isEmpty(): Boolean = dir.listFiles().isNullOrEmpty()
}
