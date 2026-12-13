package ai.rohini.app;

import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

/** Location is handed only to the app's own pages, never to anything else the WebView might show. */
public class LocationOriginTest {
  @Test
  public void ownPagesOnly() {
    assertTrue(MainActivity.isOwnOrigin("https://localhost/", "https://localhost"));
    assertTrue(MainActivity.isOwnOrigin("https://LOCALHOST", "https://localhost"));
    assertFalse(MainActivity.isOwnOrigin("http://localhost/", "https://localhost"));
    assertFalse(MainActivity.isOwnOrigin("https://evil.example/", "https://localhost"));
    assertFalse(MainActivity.isOwnOrigin(null, "https://localhost"));
    assertFalse(MainActivity.isOwnOrigin("https://localhost/", null));
    assertFalse(MainActivity.isOwnOrigin("not a url %%", "https://localhost"));
  }
}
