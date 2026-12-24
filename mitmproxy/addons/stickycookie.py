import collections
from http import cookiejar
from typing import Optional

from mitmproxy import ctx
from mitmproxy import exceptions
from mitmproxy import flowfilter
from mitmproxy import http
from mitmproxy.net.http import cookies

# (domain, port, path, host_only, secure)
TOrigin = tuple[str, int, str, bool, bool]


def _default_path(request_path: str) -> str:
    path = request_path.split("?", 1)[0]
    if not path.startswith("/") or path.count("/") <= 1:
        return "/"
    return path[: path.rfind("/")]


def ckey(attrs: dict[str, str], f: http.HTTPFlow) -> TOrigin:
    """
    Returns a (domain, port, path, host_only, secure) tuple.
    """
    if "domain" in attrs:
        domain = attrs["domain"].lstrip(".").lower()
        host_only = False
    else:
        domain = f.request.host.lower()
        host_only = True
    path = attrs.get("path", "")
    if not path.startswith("/"):
        path = _default_path(f.request.path)
    secure = "secure" in attrs
    return (domain, f.request.port, path, host_only, secure)


def domain_match(host: str, domain: str, host_only: bool = False) -> bool:
    host = host.lower()
    domain = domain.lstrip(".").lower()
    if host_only:
        return host == domain
    return cookiejar.domain_match(host, domain)  # type: ignore


def path_match(request_path: str, cookie_path: str) -> bool:
    request_path = request_path.split("?", 1)[0] or "/"
    if request_path == cookie_path:
        return True
    if cookie_path.endswith("/") and request_path.startswith(cookie_path):
        return True
    return (
        request_path.startswith(cookie_path)
        and len(request_path) > len(cookie_path)
        and request_path[len(cookie_path)] == "/"
    )


class StickyCookie:
    def __init__(self) -> None:
        self.jar: collections.defaultdict[TOrigin, dict[str, str]] = (
            collections.defaultdict(dict)
        )
        self.flt: flowfilter.TFilter | None = None

    def load(self, loader):
        loader.add_option(
            "stickycookie",
            Optional[str],
            None,
            "Set sticky cookie filter. Matched against requests.",
        )

    def configure(self, updated):
        if "stickycookie" in updated:
            if ctx.options.stickycookie:
                try:
                    self.flt = flowfilter.parse(ctx.options.stickycookie)
                except ValueError as e:
                    raise exceptions.OptionsError(str(e)) from e
            else:
                self.flt = None

    def response(self, flow: http.HTTPFlow):
        assert flow.response
        if self.flt:
            for name, (value, attrs) in flow.response.cookies.items(multi=True):
                # FIXME: We now know that Cookie.py screws up some cookies with
                # valid RFC 822/1123 datetime specifications for expiry. Sigh.
                dom_port_path = ckey(attrs, flow)

                if domain_match(flow.request.host, dom_port_path[0], dom_port_path[3]):
                    if cookies.is_expired(attrs):
                        # Remove the cookie from jar
                        self.jar[dom_port_path].pop(name, None)

                        # If all cookies of a dom_port_path have been removed
                        # then remove it from the jar itself
                        if not self.jar[dom_port_path]:
                            self.jar.pop(dom_port_path, None)
                    else:
                        self.jar[dom_port_path][name] = value

    def request(self, flow: http.HTTPFlow):
        if self.flt:
            cookie_list: list[tuple[str, str]] = []
            if flowfilter.match(self.flt, flow):
                for (domain, port, path, host_only, secure), c in self.jar.items():
                    match = [
                        domain_match(flow.request.host, domain, host_only),
                        flow.request.port == port,
                        path_match(flow.request.path, path),
                        not secure or flow.request.scheme == "https",
                    ]
                    if all(match):
                        cookie_list.extend(c.items())
                if cookie_list:
                    # FIXME: we need to formalise this...
                    flow.metadata["stickycookie"] = True
                    flow.request.headers["cookie"] = cookies.format_cookie_header(
                        cookie_list
                    )
