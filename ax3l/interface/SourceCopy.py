"""Read one local knowledge-base page without opening a model-supplied path."""

from hashlib import sha256
from itertools import islice
import json
from pathlib import Path
from types import MappingProxyType


class SourceCopy:
    name = "kb_tool"
    schema = dict(type="object", required=["url"], additionalProperties=False, properties=dict(
        url=dict(type="string", description="/ for the full directory tree or a file link."),
        start=dict(type="integer", minimum=1, description="First file line, inclusive."),
        end=dict(type="integer", minimum=1, description="Last file line, inclusive."),
        search=dict(type="string", minLength=1, description="Literal text to find across the tree or in one file."),
        offset=dict(type="integer", minimum=0, description="Next search offset."),
    ))

    def __init__(self, manifest: Path, defaults: str, contents):
        raw = manifest.read_bytes()
        index = json.loads(raw)
        self.revision = dict(release=index["release"], commit=index["commit"],
                             manifest_sha256=sha256(raw).hexdigest(), defaults=defaults)
        root = manifest.absolute().with_suffix("")
        files = {"/defaults.json": defaults}
        for name, digest in index["files"].items():
            path = root / name
            if (not name.startswith(("snake-lab/", "stubs/")) or ".." in path.parts
                    or path.resolve(strict=True) != path or not path.is_file()):
                raise ValueError(f"Invalid reference path: {name}")
            data = path.read_bytes()
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Changed reference file: {name}")
            files["/" + name] = data.decode("utf-8")
        self.files = MappingProxyType(files)

        tree = {}
        for url in sorted(files):
            branch = tree
            *parents, filename = url[1:].split("/")
            for parent in parents:
                branch = branch.setdefault(parent, {})
            branch[filename] = url
        self.contents = contents(index["release"], tree)

    def catalog(self, reporting: dict) -> dict:
        if self.name in reporting:
            raise ValueError("Source and reporting tool names overlap")
        description = ("Browse the read-only Snake Lab source copy, Python stubs and configuration defaults. "
                       "The single table of contents at / links directly to every file.")
        return reporting | {self.name: dict(name=self.name, description=description, inputSchema=self.schema)}

    def read(self, arguments: dict) -> dict:
        if (not isinstance(arguments, dict) or "url" not in arguments
                or arguments.keys() - self.schema["properties"].keys()):
            return dict(error="Invalid knowledge-base arguments")
        for key, value in arguments.items():
            spec = self.schema["properties"][key]
            if spec["type"] == "integer":
                if type(value) is not int or value < spec["minimum"]:
                    return dict(error=f"Invalid {key}")
            elif not isinstance(value, str) or not value:
                return dict(error=f"Invalid {key}")

        url = arguments["url"]
        if url != "/" and url not in self.files:
            return dict(error="Unknown knowledge-base link", contents="/")
        if "search" in arguments:
            matches = (dict(url=path, line=i, text=line) for path in self.files
                       if url == "/" or path == url
                       for i, line in enumerate(self.files[path].splitlines(), 1)
                       if arguments["search"] in line)
            offset = min(arguments.get("offset", 0), 2**31 - 1)
            page = list(islice(matches, offset, offset + 51))
            return dict(matches=page[:50], next_offset=offset + 50 if len(page) > 50 else None)
        if url == "/":
            return dict(url=url, page=self.contents)
        lines = self.files[url].splitlines(keepends=True)
        start = arguments.get("start", 1)
        end = arguments.get("end", len(lines))
        return dict(url=url, lines=len(lines), content="".join(lines[start - 1:end]))
