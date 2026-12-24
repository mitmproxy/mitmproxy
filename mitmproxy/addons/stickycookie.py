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
    return cookiejar.domain_match(host, domain)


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
    def __init__(self):
        self.jar: dict[TOrigin, cookies.TCookieAttrs] = collections.defaultdict(dict)
        self.flt: Optional[flowfilter.TFilter] = None

    def load(self, loader):
        loader.add_option(
            "stickycookie_filter", Optional[str], None, "Filter for sticky cookie."
        )

    def configure(self, updated):
        if "stickycookie_filter" in updated:
            if ctx.options.stickycookie_filter:
                try:
                    self.flt = flowfilter.parse(ctx.options.stickycookie_filter)
                except ValueError as e:
                    raise exceptions.OptionsError(str(e)) from e
            else:
                self.flt = None
            self.jar = collections.defaultdict(dict)

    def request(self, flow: http.HTTPFlow) -> None:
        if self.flt and not flowfilter.match(self.flt, flow):
            return

        cookies = flow.request.cookies
        for domain, port, path, host_only, secure in self.jar.keys():
            if port != flow.request.port:
                continue
            if secure and flow.request.scheme != "https":
                continue
            if not domain_match(flow.request.host, domain, host_only):
                continue
            if not path_match(flow.request.path, path):
                continue
            for k, v in self.jar[(domain, port, path, host_only, secure)].items():
                cookies[k] = v

        flow.request.cookies = cookies

    def response(self, flow: http.HTTPFlow) -> None:
        if self.flt and not flowfilter.match(self.flt, flow):
            return
        set_cookies = flow.response.cookies.fields
        for name, (value, attrs) in set_cookies:
            dom = ckey(attrs, flow)
            if not domain_match(flow.request.host, dom[0], dom[3]):
                continue
            if attrs.get('max-age') in ('0', '-1') or 'expires' in attrs and attrs['expires'].lower().startswith('thu, 01 jan 1970'):
                self.jar[dom].pop(name, None)
                if not self.jar[dom]:
                    del self.jar[dom]
                continue
            # We may have multiple cookies with the same name but different paths.
            # We should keep the most specific one.
            if name in self.jar[dom]:
                del self.jar[dom][name]
            self.jar[dom][name] = value
