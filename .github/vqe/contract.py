"""Read the candidate through Git, using the base branch contract after bootstrap."""
import json
import os
import pathlib
import subprocess
import tempfile


def git(*args):
    return subprocess.check_output(["git", *args])


def require(ok, message):
    if not ok:
        raise AssertionError(message)


base = os.environ["BASE"]
changed = git("diff", "--name-only", "-z", base, "HEAD").decode().split("\0")[:-1]
require(changed, "Empty candidate")
fixture = json.loads(git("show", "HEAD:.github/vqe/fixture.json"))
require(fixture == {"sequence": [1, 2, 3]}, "ORDER-01: unexpected update sequence")
print("ORDER-01 passed", flush=True)
if all(path.endswith(".md") for path in changed):
    for path in changed:
        if subprocess.run(["git", "cat-file", "-e", "HEAD:" + path]).returncode == 0:
            require(git("show", "HEAD:" + path).decode().strip(), "DOC-01: empty document")
    print("DOC-01 passed")
else:
    with tempfile.TemporaryDirectory() as tmp:
        binary = pathlib.Path(tmp) / "registry"
        test = r"""
#include "PluginAPI.h"
#include <iostream>
using namespace nebula;
struct Module final : IModule {
    std::string name;
    int tick = 0;
    Module(std::string s): name(s) {}
    std::string GetName() const override { return name; }
    bool OnRegister() override { return true; }
    void OnUpdate(float dt) override { tick++; }
    void OnShutdown() override { tick = 0; }
};
int main() {
    auto &r = PluginRegistry::Instance();
    if (!r.CreateAllModules().empty()) return 1;
    for (auto id : {"one", "two"})
        r.RegisterFactory([id]{return std::make_shared<Module>(id);});
    auto a = r.CreateAllModules(), b = r.CreateAllModules();
    if (a.size()!=2 || b.size()!=2 || a[0]==b[0] || a[1]==b[1]) return 2;
    if (a[0]->GetName()!="one" || a[1]->GetName()!="two") return 3;
    a[0]->OnUpdate(0.1f);
    if (static_cast<Module&>(*b[0]).tick != 0) return 4;
    std::cout << "REGISTRY-01 REGISTRY-02\n";
}
"""
        subprocess.run(["g++", "-std=c++17", "-Iengine/core", "engine/core/PluginAPI.cpp",
                        "-x", "c++", "-", "-o", binary], input=test.encode(), check=True, timeout=60)
        output = subprocess.check_output([binary], timeout=10)
        require(output == b"REGISTRY-01 REGISTRY-02\n", "Registry evidence missing")
        print(output.decode())
