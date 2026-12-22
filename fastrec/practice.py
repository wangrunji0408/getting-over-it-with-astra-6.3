import hashlib
import os
import struct
import subprocess as sp
import xml.etree.ElementTree as ET
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)
src = (
    Path.home()
    / "Library/Application Support/Steam/steamapps/common/Getting Over It/GettingOverIt.app"
)
app = root / "Practice.app"
lib = Path("Contents/Frameworks/GameAssembly.dylib")
data = bytearray((src / lib).read_bytes())
assert (
    hashlib.sha256(data).hexdigest()
    == "24605cb6a350f967b4144d6c9bcfb68b6badffc72bdda20ab825c2d4d42178b6"
)
base = 96288768


def put(addr, op):
    struct.pack_into("<I", data, base + addr, op)


def branch(addr, dest, link=False):
    put(addr, (0x94000000 if link else 0x14000000) | (((dest - addr) // 4) & 0x3FFFFFF))


# Resume the isolated run when a save exists.
profile = next(root.glob("Library/*/*/SaveSystem/Cloud/local/profile.xml"))
resume = "SaveGame0" in profile.read_text() and "--new" not in os.sys.argv
branch(0x3C08DC, 0x3C13EC if resume else 0x3C1410)
# Keep the desktop pointer unlocked and visible.
for a in (0x2033F20, 0x2033E90):
    put(a, 0xD65F03C0)
# Retain the window size from the launch arguments across monitor changes.
for a in (0x2014898, 0x2014988):
    put(a, 0xD65F03C0)
# Read two floats in place of the local mouse / stick sample.
# Send player, hammer and cursor positions to the local driver.
asm = """
.text
sub sp,sp,#160
mov x0,x19
mov x1,#0
brk #1
mov x1,#0
brk #2
stp s0,s1,[sp]
ldr x0,[x19,#0x30]
cbz x0, noTip
mov x1,#0
brk #2
noTip:
stp s0,s1,[sp,#8]
ldr x0,[x19,#0x68]
cbz x0,noCursor
mov x1,#0
brk #3
noCursor:
stp s0,s1,[sp,#16]

sample:
str xzr,[sp,#24]
adr x0,input
adr x1,rb
brk #4
cbz x0,done
str x0,[sp,#128]
mov x3,x0
add x0,sp,#24
mov x1,#8
mov x2,#1
brk #7
ldr x0,[sp,#128]
brk #6
done:
ldr x8,[sp,#24]
str xzr,[sp,#24]
cbz x8, finish
mov x0,x19
mov x1,sp
adr x2,state
blr x8
b finish
brk #9
str s0,[sp,#32]
brk #10
str s0,[sp,#36]
ldp x8,x9,[x19,#0x40]
stp x8,x9,[sp,#40]
str xzr,[sp,#56]
ldr x8,[x19,#0xd0]
cbz x8,skipContact
ldrb w9,[x8,#0x54]
str w9,[sp,#60]
ldr x0,[x8,#0x28]
cbz x0,skipContact
mov x1,#0
brk #11
str w0,[sp,#56]
skipContact:
"""
for i, (field, method) in enumerate([(32, 12), (32, 13), (40, 14), (40, 15), (40, 16)]):
    asm += f"""
ldr x0,[x19,#{field}]
mov x1,#0
brk #{method}
str s0,[sp,#{64 + 4 * i}]
"""
asm += """
ldr x0,[x19,#0x68]
mov x1,#0
brk #18
stp s0,s1,[sp,#84]
"""
for i, srcReg in enumerate(["mov x0,x19", "ldr x0,[x19,#0x30]"]):
    asm += f"""
stp xzr,xzr,[sp,#{96 + i * 16}]
{srcReg}
adrp x8, #37326848
ldr x1,[x8,#0x770]
brk #17
cbz x0,skip{i}
str x0,[sp,#128]
mov x1,#0
brk #18
stp s0,s1,[sp,#{96 + i * 16}]
ldr x0,[sp,#128]
mov x1,#0
brk #19
str s0,[sp,#{104 + i * 16}]
ldr x0,[sp,#128]
mov x1,#0
brk #20
str s0,[sp,#{108 + i * 16}]
skip{i}:
"""
asm += f"""
ldrb w8,[x19,#0x90]
str w8,[sp,#92]
adr x0,trace
adr x1,ab
mov x2,#128
bl writeFrame
finish:
ldp s9,s10,[sp,#24]
ldrb w8,[x19,#0x119]
add sp,sp,#160
brk #8
writeFrame:
stp x2,x30,[sp,#136]
brk #4
cbz x0,skipWrite
str x0,[sp,#128]
mov x3,x0
mov x0,sp
ldr x1,[sp,#136]
mov x2,#1
brk #5
ldr x0,[sp,#128]
brk #6
skipWrite:
ldr x30,[sp,#144]
ret
ab: .asciz "ab"
trace: .asciz "fb"
wb: .asciz "wb"
rb: .asciz "rb"
state: .asciz "{root}/state.bin"
input: .asciz "{root}/input.bin"
"""
worker = "--worker" in os.sys.argv
stream = "--stream" in os.sys.argv
if stream:
    assert worker
if worker:
    assert "--checkpoints" in os.sys.argv
    assert not (root / "play.py").exists(), (
        "Build the worker only in its separate folder"
    )
    asm = asm[: asm.index("adr x0,state")] + "brk #21\n" + asm[asm.index("done:") :]
    asm = asm[: asm.index("adr x0,trace")] + "brk #22\n" + asm[asm.index("finish:") :]
    if stream:
        # Query the policy only after all pre-action features have been sampled.
        asm = asm.replace("brk #21", "str xzr,[sp,#24]").replace("brk #22", "brk #21")
Path("practice.s").write_text(asm)
sp.run(["clang", "-arch", "arm64", "-c", "practice.s", "-o", "practice.o"], check=True)
obj = Path("practice.o").read_bytes()
section = obj.index(b"__text")
size, off = struct.unpack_from("<QI", obj, section + 40)
start = 0x4460E0
print("bytes", size)
assert 0 < size <= 0x4463AC - start
data[base + start : base + start + size] = obj[off : off + size]
for i, dest in enumerate(
    [
        0x204927C,
        0x20618EC,
        0x20E0EC0,
        0x23E7450,
        0x23E74E0,
        0x23E7408,
        0x23E7468,
        0x446034,
        0x205A91C,
        0x205AAFC,
        0xCB38BC,
        0x20E28DC,
        0x20E299C,
        0x20E2EB0,
        0x20E2F70,
        0x20E21E4,
        0x6DC69C,
        0x20E1308,
        0x20E107C,
        0x20E14C4,
    ],
    1,
):
    mark = struct.pack("<I", 0xD4200000 + i * 32)
    if worker and i == 7:
        continue
    assert mark in obj[off : off + size]
    for j in range(0, size - 3, 4):
        if obj[off + j : off + j + 4] == mark:
            branch(start + j, dest, i != 8)
if worker:
    for i, dest in [(21, 0x263B500), (22, 0x263B600)]:
        if stream and i == 22:
            continue
        branch(
            start + obj.index(struct.pack("<I", 0xD4200000 + i * 32), off) - off,
            dest,
            True,
        )
# Observe even a reset step where the game deliberately bypasses mouse input.
branch(0x446030, start)
put(0x4460C8, 0xF9403A68)  # ldr x8,[x19,#112]
put(0x4460CC, 0xF9008268)  # str x8,[x19,#256]
put(0x4460D0, 0xF9003A7F)  # str xzr,[x19,#112]
put(0x4460D4, 0x1E204123)  # fmov s3,s9
put(0x4460D8, 0x1E204144)  # fmov s4,s10
branch(0x4460DC, 0x4463AC)
if "--native-mouse" not in os.sys.argv:
    # Linux's input bridge rejoins FixedUpdate after the mouse path clears
    # +0x11a. Preserve its reset value so both cursor branches match training.
    assert data[base + 0x4463E8 : base + 0x4463EC] == bytes.fromhex("7f6a0439")
    put(0x4463E8, 0xD503201F)
# Optional quick save/load for this exact build. Use the game's own serializer.
if "--checkpoints" in os.sys.argv:
    if "--worker" in os.sys.argv:
        # Let LoadSceneAsync activate when ready without waiting for menu animation.
        assert resume
        put(0x439548, 0x52800028)
        put(0x43959C, 0x52800021)
    code = Path("checkpoint.s").read_text()
    if worker:
        code += (
            "\n.org 0x500\n"
            + (".set STREAM,1\n" if stream else "")
            + Path("batch.s").read_text()
        )
    code = code.replace("@ROOT@", str(root))
    sp.run(
        ["clang", "-arch", "arm64", "-x", "assembler", "-c", "-", "-o", "checkpoint.o"],
        input=code,
        text=True,
        check=True,
    )
    obj = Path("checkpoint.o").read_bytes()
    size, off = struct.unpack_from("<QI", obj, obj.index(b"__text") + 40)
    start = 0x263B000
    assert start + size <= 0x263C000 and not any(
        data[base + start : base + start + size]
    )
    data[base + start : base + start + size] = obj[off : off + size]
    targets = [
        0x23E7450,
        0x23E7468,
        0x23E7408,
        0x23E7B40,
        0x44F2A4,
        0x2796B0,
        0x27B920,
        0x27BE5C,
        0x1582DA4,
        0x1D81E28,
        0x44D5B0,
        0x4501F8,
        0x44E630,
        0x23E74E0,
        0x23E7924,
        0x44F288,
    ]
    targets.append(0x205AC10)
    targets.append(0x205AB3C)
    if stream:
        targets.append(0x23E742C)
    for i, dest in enumerate(targets, 1):
        if not worker and i == 17:
            continue
        mark = struct.pack("<I", 0xD4200000 + i * 32)
        assert mark in obj[off : off + size]
        for j in range(0, size - 3, 4):
            if obj[off + j : off + j + 4] == mark:
                branch(start + j, dest, i != 16)
    branch(0x44F284, start)
if "--check" in os.sys.argv:
    raise SystemExit
assert not (app / lib).samefile(src / lib)
(app / lib).write_bytes(data)
# Unity 6000.6.9f1 PlayerSettings, validated by decoding the object.
settings = Path("Contents/Resources/Data/globalgamemanagers")
raw = bytearray((src / settings).read_bytes())
assert raw[1360 + 384 : 1360 + 420] == bytes.fromhex(
    "8007000038040000900100002c0100000100000001000000010000000100000001010001"
)
raw[1360 + 418] = 1
if worker or "--mute" in os.sys.argv:
    # AudioManager (1.85): -noaudio alone doesn't reliably mute macOS.
    assert (
        raw[42400:42460].hex()
        == "0000803f0000803f0100803f020000000000000000040000000200002000000000000000000000000001000000000000000000000200000080bb0000"
    )
    struct.pack_into("<f", raw, 42400, 0.0)
    raw[42440] = 1
(app / settings).write_bytes(raw)
sp.run(["codesign", "--deep", "-f", "-s", "-", app], check=True)
for file in root.glob("Library/*/*/SaveSystem/Local/settings.xml*"):
    t = ET.parse(file)
    for v in t.findall(".//SaveValue"):
        val = {
            "Fullscreen": "0",
            "ResolutionWidth": "1920",
            "ResolutionHeight": "1080",
            "MotionBlur": "0",
            "Quality": "1",
            "Vsync": "0",
        }.get(v.findtext("Key"))
        if val:
            v.find("Value").text = val
    t.write(file, encoding="utf-8", xml_declaration=True)
Path("input.bin").write_bytes(bytes(8))
