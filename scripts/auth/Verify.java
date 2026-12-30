import java.io.IOException;
import java.net.*;

public final class Verify {
    public static void main(String[] args) throws ClassNotFoundException {
        if (args.length == 1 && args[0].equals("--load-only")) {
            Class.forName("cloud.https.Handler");
            return;
        }
        boolean ok = true;
        for (String endpoint : new String[] {
                "https://discovery.minecraftservices.com/minecraft/client",
                "https://api.minecraftservices.com/publickeys"}) {
            URI uri = URI.create(endpoint);
            HttpURLConnection conn = null;
            try {
                conn = (HttpURLConnection) uri.toURL().openConnection(Proxy.NO_PROXY);
                conn.setConnectTimeout(5000);
                conn.setReadTimeout(5000);
                conn.setInstanceFollowRedirects(false);
                int status = conn.getResponseCode();
                System.out.println(uri.getHost() + " HTTP " + status);
                if (status != 200) ok = false;
            } catch (IOException ex) {
                System.err.println(uri.getHost() + " " + ex);
                ok = false;
            } finally {
                if (conn != null) conn.disconnect();
            }
        }
        if (!ok) System.exit(1);
    }
}
