from mitmproxy import contentviews
from mitmproxy import tcp
from pygcloud.uap._structs import UAPHead


class UAPContentView(contentviews.Contentview):
    @property
    def name(self):
        return "UAP"

    def prettify(self, data: bytes, metadata: contentviews.Metadata) -> str:
        if not isinstance(metadata.flow, tcp.TCPFlow):
            return "Invalid - No TCP flow"

        if metadata.tcp_message is None:
            return "Invalid - No TCP message"

        hdr = UAPHead.from_bytes(metadata.tcp_message.content, ">")
        body = metadata.tcp_message.content[hdr.base.head_length :]

        return f"{hdr}\n{body.hex()}"


contentviews.add(UAPContentView)
