"""The client's DeathLink: the cfg line it writes for the mod, the death lines it sends on, and the
DeathLinks it writes to ap_death_in.txt for the mod to apply."""

import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

AP = str(paths.APTEST)
paths.install_world()
sys.path.insert(0, AP)
os.chdir(AP)

from worlds.ff_resonance.client import (DEATH_ECHO_WINDOW, DEATH_IN_FILE, DEATH_PROTOCOL,  # noqa: E402
                                        FFResonanceContext)

SESSION = "S:0:1"
HELLO = f"hello\t0.64.7\t{DEATH_PROTOCOL}"
failures = 0


def check(name, cond, detail=""):
    global failures
    print(("ok  " if cond else "FAIL") + " " + name + ("" if cond else f": {detail}"))
    failures += 0 if cond else 1


async def context():
    folder = tempfile.mkdtemp()
    os.makedirs(os.path.join(folder, "Scripts"))
    open(os.path.join(folder, "Scripts", "main.lua"), "w").close()
    ctx = FFResonanceContext(None, None, folder)
    ctx.slot, ctx.team = 1, 0
    ctx.player_names = {1: "Me", 2: "Friend"}
    ctx.session_key = SESSION
    ctx.death_link = True
    ctx.connected_at = time.time()
    ctx.start_session()
    ctx.sent_deaths = []

    async def fake_send_death(text=""):
        ctx.sent_deaths.append(text)

    ctx.send_death = fake_send_death
    return ctx


def write_out(ctx, *lines):
    with open(ctx.out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def in_lines(ctx):
    with open(ctx.in_path, encoding="utf-8") as f:
        return f.read().splitlines()


async def poll(ctx):
    ctx.read_new_output()
    await ctx.send_mod_deaths()


async def main():
    # the cfg line: none for a seed without DeathLink, then the last one written wins
    ctx = await context()
    ctx.death_link = False
    ctx.write_death_config()
    check("no cfg line without DeathLink", "cfg\tdeathlink\t0" not in in_lines(ctx), in_lines(ctx))
    ctx.death_link = True
    ctx.write_death_config()
    ctx.write_death_config()
    check("one cfg line when on", in_lines(ctx).count("cfg\tdeathlink\t1") == 1, in_lines(ctx))
    ctx.death_link = False
    ctx.write_death_config()
    ctx.death_link = True
    ctx.write_death_config()
    cfg = [line for line in in_lines(ctx) if line.startswith("cfg\tdeathlink")]
    check("on, off, on: written each time", cfg == ["cfg\tdeathlink\t1", "cfg\tdeathlink\t0", "cfg\tdeathlink\t1"], cfg)

    # a received DeathLink is written for the mod, tabs cleaned, with a growing sequence
    ctx = await context()
    ctx.on_deathlink({"time": time.time(), "source": "Friend", "cause": "Friend fell\tover"})
    ctx.flush_death()
    with open(os.path.join(ctx.mod_folder, DEATH_IN_FILE), encoding="utf-8") as f:
        fields = f.read().rstrip("\n").split("\t")
    check("written for the mod", fields[0] == SESSION and fields[3:] == ["Friend", "Friend fell over"], fields)
    first = int(fields[1])
    time.sleep(0.01)
    ctx.on_deathlink({"time": time.time(), "source": "Friend", "cause": "again"})
    ctx.flush_death()
    with open(ctx.death_path, encoding="utf-8") as f:
        check("the sequence grows", int(f.read().split("\t")[1]) > first)
    ctx.on_deathlink({"time": time.time(), "source": "Me", "cause": "x"})
    check("our own name is not queued", ctx.death_to_apply is None, ctx.death_to_apply)
    ctx.death_link = False
    ctx.on_deathlink({"time": time.time(), "source": "Friend", "cause": "x"})
    check("off: not queued", ctx.death_to_apply is None, ctx.death_to_apply)
    ctx.start_session()
    check("a new session removes an old DeathLink", not os.path.exists(ctx.death_path))

    # a wipe the mod reports is sent once, with its cause or a default
    ctx = await context()
    write_out(ctx, HELLO, f"seed\t{SESSION}", f"death\t1\t{int(time.time())}\tThe party was wiped out")
    await poll(ctx)
    check("a wipe is sent", ctx.sent_deaths == ["The party was wiped out"], ctx.sent_deaths)
    ctx.out_offset = 0
    await poll(ctx)
    check("a resync sends it once", len(ctx.sent_deaths) == 1, ctx.sent_deaths)
    ctx = await context()
    write_out(ctx, HELLO, f"seed\t{SESSION}", f"death\t1\t{int(time.time())}")
    await poll(ctx)
    check("the default cause", ctx.sent_deaths == ["Me's party was wiped out."], ctx.sent_deaths)

    # lines that are not sent: another seed, before connecting, malformed, DeathLink off
    for name, lines, setup in [
        ("another seed's", ["seed\tOTHER:0:1", f"death\t1\t{int(time.time())}\tx"], None),
        ("one from before connecting", [f"seed\t{SESSION}", f"death\t1\t{int(time.time()) - 600}\tx"], None),
        ("malformed lines", [f"seed\t{SESSION}", "death\t1", "death\t2\tsoon\tx"], None),
        ("DeathLink off", [f"seed\t{SESSION}", f"death\t1\t{int(time.time())}\tx"], "off"),
    ]:
        ctx = await context()
        if setup == "off":
            ctx.death_link = False
        write_out(ctx, HELLO, *lines)
        await poll(ctx)
        check(f"not sent: {name}", ctx.sent_deaths == [], ctx.sent_deaths)

    # a wipe right after a DeathLink was passed on is its echo; a later one is real
    ctx = await context()
    ctx.on_deathlink({"time": time.time(), "source": "Friend", "cause": "x"})
    ctx.flush_death()
    write_out(ctx, HELLO, f"seed\t{SESSION}", f"death\t1\t{int(time.time()) + 2}\tx")
    await poll(ctx)
    check("no echo", ctx.sent_deaths == [], ctx.sent_deaths)
    ctx = await context()
    ctx.on_deathlink({"time": time.time(), "source": "Friend", "cause": "x"})
    ctx.flush_death()
    write_out(ctx, HELLO, f"seed\t{SESSION}", f"death\t1\t{int(time.time() + DEATH_ECHO_WINDOW + 5)}\treal")
    await poll(ctx)
    check("a later wipe is sent", ctx.sent_deaths == ["real"], ctx.sent_deaths)

    # two wipes in one poll send one DeathLink, and the next soon after waits
    ctx = await context()
    now = int(time.time())
    write_out(ctx, HELLO, f"seed\t{SESSION}", f"death\t1\t{now}\ta", f"death\t2\t{now + 1}\tb")
    await poll(ctx)
    write_out(ctx, HELLO, f"seed\t{SESSION}", f"death\t3\t{now + 2}\tc")
    ctx.out_head, ctx.out_offset = b"", 0
    await poll(ctx)
    check("at most one every few seconds", ctx.sent_deaths == ["a"], ctx.sent_deaths)

    # an older mod: the protocol is read from hello, and DeathLink warns once
    ctx = await context()
    write_out(ctx, "hello\t0.64.6\t2", f"seed\t{SESSION}")
    ctx.read_new_output()
    check("the protocol from hello", (ctx.mod_version, ctx.mod_protocol) == ("0.64.6", 2),
          (ctx.mod_version, ctx.mod_protocol))
    ctx.check_death_support()
    check("an old mod is warned about", ctx.death_warned)


asyncio.run(main())
print("failures:", failures)
sys.exit(1 if failures else 0)
