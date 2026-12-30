package cloud.https;

import java.io.IOException;
import java.net.*;
import java.util.Set;

// Some authlib versions explicitly pass Proxy.NO_PROXY. Limit the override
// to these HTTPS destinations and keep the JDK's certificate/hostname checks.
public final class Handler extends sun.net.www.protocol.https.Handler {
    private static final Set<String> AUTH = Set.of(
        "discovery.minecraftservices.com", "api.minecraftservices.com",
        "sessionserver.mojang.com", "api.mojang.com");

    @Override
    protected URLConnection openConnection(URL url, Proxy original) throws IOException {
        if (AUTH.contains(url.getHost()) && (url.getPort() == -1 || url.getPort() == 443)) {
            String host = System.getProperty("mc.auth.proxyHost");
            int port = Integer.parseInt(System.getProperty("mc.auth.proxyPort"));
            return super.openConnection(url, new Proxy(Proxy.Type.HTTP, new InetSocketAddress(host, port)));
        }
        return super.openConnection(url, original);
    }
}
