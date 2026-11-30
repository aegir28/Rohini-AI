package app.rohini.v2.ui

fun formatInstant(iso: String?): String = try {
    java.time.format.DateTimeFormatter.ofLocalizedDateTime(java.time.format.FormatStyle.MEDIUM, java.time.format.FormatStyle.SHORT)
        .withZone(java.time.ZoneId.systemDefault()).withLocale(java.util.Locale.getDefault())
        .format(java.time.Instant.parse(iso))
} catch (e: Exception) { iso.orEmpty() }
