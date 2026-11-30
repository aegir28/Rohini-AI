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
    fun encrypt(plain: ByteArray): ByteArray

    /** Throws [CryptoException] if the blob is damaged, was written with another key, or is too short. */
    fun decrypt(blob: ByteArray): ByteArray
}

class CryptoException(message: String, cause: Throwable? = null) : Exception(message, cause)

/** AES-256-GCM with a random 12-byte nonce. The key comes from [keyProvider] (Android Keystore on device, any key in tests). */
class AesGcmAead(private val keyProvider: () -> SecretKey) : Aead {
    constructor(key: SecretKey) : this({ key })

    private val random = SecureRandom()

    override fun encrypt(plain: ByteArray): ByteArray {
        val nonce = ByteArray(NONCE_BYTES).also(random::nextBytes)
        val cipher = Cipher.getInstance(TRANSFORM)
        cipher.init(Cipher.ENCRYPT_MODE, keyProvider(), GCMParameterSpec(TAG_BITS, nonce))
        return nonce + cipher.doFinal(plain)
    }

    override fun decrypt(blob: ByteArray): ByteArray {
        if (blob.size < NONCE_BYTES + TAG_BITS / 8) throw CryptoException("blob too short")
        try {
            val cipher = Cipher.getInstance(TRANSFORM)
            cipher.init(Cipher.DECRYPT_MODE, keyProvider(), GCMParameterSpec(TAG_BITS, blob.copyOfRange(0, NONCE_BYTES)))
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
 * in file names). A damaged or unreadable entry reads as missing and is deleted.
 */
class SecureCache(private val dir: File, private val aead: Aead) {
    init { dir.mkdirs() }

    private fun file(key: String): File {
        val h = java.security.MessageDigest.getInstance("SHA-256").digest(key.toByteArray()).joinToString("") { "%02x".format(it) }
        return File(dir, "$h.bin")
    }

    @Synchronized
    fun putBytes(key: String, data: ByteArray) {
        val f = file(key)
        val tmp = File(dir, f.name + ".tmp")
        tmp.writeBytes(aead.encrypt(data))
        if (!tmp.renameTo(f)) { f.delete(); tmp.renameTo(f) }
    }

    @Synchronized
    fun getBytes(key: String): ByteArray? {
        val f = file(key)
        if (!f.exists()) return null
        return try { aead.decrypt(f.readBytes()) } catch (e: Exception) { f.delete(); null }
    }

    fun putString(key: String, value: String) = putBytes(key, value.toByteArray(Charsets.UTF_8))
    fun getString(key: String): String? = getBytes(key)?.toString(Charsets.UTF_8)

    @Synchronized
    fun remove(key: String) { file(key).delete() }

    @Synchronized
    fun clearAll() { dir.listFiles()?.forEach { it.delete() } }

    fun isEmpty(): Boolean = dir.listFiles().isNullOrEmpty()
}
