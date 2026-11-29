"""Process-local Windows path fixes for certora-cli 8.20.3.

Activated only by certora's PowerShell runners. The official entry point,
compiler, CVL parser/typechecker and bytecode remain unchanged.
"""
import importlib.abc
import importlib.machinery
import importlib.metadata
import os
import sys
from pathlib import Path


PATCHES = {
    "CertoraProver.certoraBuild": (
        ("contract_file_abs = str(Util.abs_norm_path(contract_file))",
         "contract_file_abs = Util.abs_posix_path(contract_file)"),
        ("contract_file_rel = os.path.relpath(Path(contract_file_abs), compile_wd)",
         "contract_file_rel = Util.as_posix(os.path.relpath(Path(contract_file_abs), compile_wd))"),
        ("if contract_file in data[CONTRACTS]:",
         "if Util.as_posix(contract_file) in data[CONTRACTS]:"),
        ("return contract_file\n        orig = resolved_to_orig",
         "return Util.as_posix(contract_file)\n        orig = resolved_to_orig"),
        ("e_file, e_contract = str(entry).split(':')",
         "e_file, e_contract = str(entry).rsplit(':', 1)"),
        ('address_and_contract[1].split(":")[1]',
         'address_and_contract[1].rsplit(":", 1)[1]'),
        ("result = dict1.copy()\n        for key, inner_dict in dict2.items():",
         "result = {Util.abs_posix_path(k): v.copy() for k, v in dict1.items()}\n"
         "        for key, inner_dict in dict2.items():\n"
         "            key = Util.abs_posix_path(key)"),
    ),
    "CertoraProver.certoraVerifyGenerator": (
        ("spec_file_to_orig_imports[str(spec_file)]",
         "spec_file_to_orig_imports[spec_file.as_posix()]"),
        ("str(Path(k).relative_to(Path().resolve()))",
         "Path(k).relative_to(Path().resolve()).as_posix()"),
        # The cloud Prover runs on Linux and opens these keys verbatim inside .certora_sources.
        ("                    return res\n                else:\n                    return path",
         "                    return Path(res).as_posix()\n                else:\n                    return path"),
    ),
    # Source paths the Linux Prover opens for reports and traces. Type ids (canonicalId) stay as compiled.
    "CertoraProver.certoraBuildDataClasses": (
        ('"original_file": Util.find_filename_in(Util.get_certora_sources_dir(), self.original_file) or self.original_file,',
         '"original_file": Util.as_posix(Util.find_filename_in(Util.get_certora_sources_dir(), self.original_file) or self.original_file),'),
        ('"file": self.report_source_file,',
         '"file": self.report_source_file and Util.as_posix(self.report_source_file),'),
        ('"srclist": self.report_srclist,',
         '"srclist": {k: Util.as_posix(v) for k, v in self.report_srclist.items()},'),
    ),
    "Shared.certoraUtils": (
        ("split = cmd.split()", "split = shlex.split(cmd)"),
        ("subprocess.run(jar_cmd, shell=False, universal_newlines=True, stderr=subprocess.PIPE, stdout=stdout_stream)",
         "subprocess.run(jar_cmd[:1] + ['-Dstderr.encoding=UTF-8', '-Dsun.stderr.encoding=UTF-8'] "
         "+ jar_cmd[1:], shell=False, encoding='utf-8', stderr=subprocess.PIPE, stdout=stdout_stream)"),
        ("        if is_windows():\n            build_dir = Path(\".\")\n", ""),
    ),
}


class WindowsCliLoader(importlib.machinery.SourceFileLoader):
    def get_code(self, fullname):
        source = Path(self.path).read_text(encoding="utf-8")
        for original, replacement in PATCHES[fullname]:
            if original not in source:
                raise ImportError(f"Certora Windows compatibility: missing anchor in {fullname}: {original}")
            source = source.replace(original, replacement)
        return self.source_to_code(source, self.path)


class WindowsCliFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname not in PATCHES:
            return None
        spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
        if spec is None or spec.origin is None:
            raise ImportError(f"Certora Windows compatibility: cannot locate {fullname}")
        spec.loader = WindowsCliLoader(fullname, spec.origin)
        return spec


if os.name == "nt" and os.environ.get("GLINA_CERTORA_WINDOWS_CLI") == "1":
    if importlib.metadata.version("certora-cli") != "8.20.3":
        sys.exit("The Certora Windows compatibility layer requires certora-cli 8.20.3.")
    sys.meta_path.insert(0, WindowsCliFinder())
