"""Final Fantasy Resonance client: connects the FFRArchipelago mod to an Archipelago server.

The mod and this client talk through two text files in the mod folder (see the repo's README,
"Bridge format"). This client:
  * writes every item the server sends into ap_in.txt, numbered by its Archipelago index, after a
    `seed` line naming the seed and slot, plus `cfg blank 1` so the mod blanks vanilla chest
    rewards;
  * scouts the slot's locations once per session (no hints are made) and writes a `scout` line
    for each, so the mod can say in the chest pop-up what a chest holds and for whom;
  * reads ap_out.txt and sends each `check` the mod reports as a LocationCheck. Only lines after
    the mod's own `seed` line for this seed and slot count, so checks from another seed or from
    before connecting are ignored;
  * sends the goal once enough Tablet Shards have been received, or once a `story` report reaches
    the goal checkpoint, whichever the seed asks for;
  * with death_link on, sends a DeathLink when the mod reports a party wipe (`death` line in
    ap_out.txt), and writes a received DeathLink to ap_death_in.txt; in a battle the mod then ends it as lost;
  * rewrites ap_alive.txt every few seconds while connected to its slot, so the mod's title entry
    starts a new game only with the client connected;
  * with Universal Tracker installed, shows its Tracker tab in this window, so no second client
    is needed (idea 58).
"""

from __future__ import annotations

import asyncio
import base64
import os
import re
import sys
import time
from typing import Any

import Utils
from CommonClient import (ClientCommandProcessor, CommonContext, get_base_parser, gui_enabled, handle_url_arg,
                          logger, server_loop)
from NetUtils import ClientStatus, NetworkItem

from .data import FRAGMENT_ITEM, ITEMS
from .items import CLASSIFICATIONS
from .locations import LOCATION_KEY_TO_ID
from .version import world_build, world_version

# Idea 58: with Universal Tracker installed (tracker.apworld), this client is its context too, and
# gets its Tracker tab and commands. Without it, a plain CommonContext.
try:
    from worlds.tracker.TrackerClient import TrackerCommandProcessor as BaseCommandProcessor
    from worlds.tracker.TrackerClient import TrackerGameContext as BaseContext
    TRACKER = True
except ImportError:
    BaseCommandProcessor, BaseContext = ClientCommandProcessor, CommonContext
    TRACKER = False

LOCATION_ID_TO_KEY = {location_id: key for key, location_id in LOCATION_KEY_TO_ID.items()}

GAME = "Final Fantasy Resonance"
POLL_SECONDS = 0.5
ALIVE_SECONDS = 2     # ap_alive.txt is rewritten this often while connected; the mod allows 10 s
GOAL_MESSAGE = "Goal complete!"
GOAL_MESSAGE_LINE = f"msg\t{GOAL_MESSAGE}"
SHARD_GOAL = "tablet_shards"
FINAL_GOAL = "final_boss"
FINAL_BATTLE = 9056   # Rain against Sol, reported by the mod as `won 9056`
ENDING_STORY = 9000   # the ending sets this after its scenes: the goal if the win was missed
SHARD_ITEM = next(ap_id for ap_id, info in ITEMS.items() if info["name"] == "Tablet Shard")
OUT_HEAD_BYTES = 256  # the mod's hello and seed lines open the file, well inside this
DEATH_IN_FILE = "ap_death_in.txt"   # client -> mod: the last DeathLink received (one line, rewritten)
DEATH_PROTOCOL = 3    # the mod protocol (third field of `hello`) that reports and applies DeathLinks
DEATH_SEND_GAP = 5.0  # seconds: at most one DeathLink sent this often
DEATH_MODES = {"death": "death", "doom": "doom", "hp_loss": "hp"}   # death_link_mode -> the mod's word
DEATH_STALE = 10.0    # a death line older than this when the client connected is from an earlier run
DEATH_QUEUE_SECONDS = 10.0  # a received DeathLink that cannot be written this long is dropped


def clean(text: Any) -> str:
    return " ".join(str(text).split())


def server_label(address: str) -> str:
    """The server as a save card shows it: archipelago.gg:38281, without ws:// or wss://."""
    return address.split("://", 1)[-1].rstrip("/")


def with_count(name: str, held: int, need: int) -> str:
    """An item's name with its goal count. Past the need, only the count shows."""
    return f"{name} ({held}/{need})" if held <= need else f"{name} ({held})"


def encode_scout(key: str, name: str, player: str, flags: Any, own: int) -> str:
    raw = "\t".join(clean(x) for x in (key, name, player, flags, own))
    return base64.b64encode(raw.encode("utf-8")).decode("ascii")


def decode_scout(encoded: str) -> list[str]:
    return base64.b64decode(encoded.encode("ascii")).decode("utf-8").split("\t")


def out_file_head(start: bytes) -> bytes:
    """The start of ap_out.txt through its first `seed` line, or b"" if that line is not there yet.
    The mod starts the file over for a new session with its hello and seed lines, so a new head
    means a new file."""
    end = 0
    for line in start.split(b"\n")[:-1]:
        end += len(line) + 1
        if line.startswith(b"seed\t"):
            return start[:end]
    return b""


class FFResonanceCommandProcessor(BaseCommandProcessor):
    ctx: FFResonanceContext

    def _cmd_modfolder(self, path: str = "") -> bool:
        """Show the FFRArchipelago mod folder, or set it for this session."""
        if path:
            self.ctx.set_mod_folder(path)
        self.output(f"Mod folder: {self.ctx.mod_folder}")
        return True

    def _cmd_resync(self) -> bool:
        """Ask the mod to report every chest and shiny the save says is looted, and resend all checks."""
        self.ctx.write_line("sync")
        self.ctx.out_offset = 0
        self.ctx.out_scope = None
        self.ctx.out_head = b""
        self.output("Resync requested.")
        return True

    def _cmd_deathlink(self) -> bool:
        """Turn DeathLink on or off for this session. The seed's death_link option sets the start."""
        if self.ctx.session_key is None:
            self.output("Connect to the server first.")
            return False
        self.ctx.death_link = not self.ctx.death_link
        Utils.async_start(self.ctx.update_death_link(self.ctx.death_link), name="DeathLink tag")
        self.ctx.write_death_config()
        self.output(f"DeathLink is {'on' if self.ctx.death_link else 'off'}.")
        return True

    def _cmd_bind(self) -> bool:
        """Link the save that is loaded in the game to this seed. A new game is linked by itself."""
        if self.ctx.session_key is None:
            self.output("Connect to the server first.")
            return False
        self.ctx.write_line("bind")
        self.output("Asked the mod to link the loaded save to this seed. Watch for the message in game.")
        return True


class FFResonanceContext(BaseContext):
    game = GAME
    items_handling = 0b111          # every item for this slot comes from the server, own items too
    # Universal Tracker adds the "Tracker" tag, which connects with no game and sends no checks.
    # This client plays the slot, so it keeps CommonContext's tags.
    tags = set(CommonContext.tags)
    want_slot_data = True
    command_processor = FFResonanceCommandProcessor

    def __init__(self, server_address: str | None, password: str | None, mod_folder: str) -> None:
        super().__init__(server_address, password)
        self.mod_folder = ""
        self.set_mod_folder(mod_folder)
        self.session_key: str | None = None   # "<seed name>:<team>:<slot>" once connected
        self.room_seed_name: str | None = None  # captured from RoomInfo because AP 0.6.7 does not store it
        self.goal = 8050
        self.goal_kind = "story_checkpoint"
        self.shards_needed = 99
        self.items_written = 0                # item lines already in ap_in.txt for this session
        self.slot_data: dict = {}             # the Connected packet's, to write the seed's settings again
        self.out_offset = 0
        self.out_scope: str | None = None     # the seed key the ap_out.txt lines being read belong to
        self.out_head = b""                   # out_file_head of the ap_out.txt being read
        self.max_story = 0
        self.battles_won: set[int] = set()
        self.where: tuple[int, int, int, int] | None = None   # the mod's last `where` line: map, x, y, z
        self.where_sent: tuple[int, int, int, int] | None = None  # the last one put in data storage
        self.stars: dict[str, int] | None = None   # the mod's last `stars` line: Vision id -> stars
        self.stars_sent: dict[str, int] | None = None
        self.mod_version: str | None = None
        self.goal_announced = False           # the in-game toast was sent; a reconnect re-sends only the status
        self.scouts_written = False           # scout lines are in ap_in.txt for this session
        self.starting_party: list[int] = []
        self.lock_needs = (0, 0, 0)           # the final boss lock: characters, visions, Crystal Fragments
        self.alive_written = 0.0              # when ap_alive.txt was last written
        self.lock_written: tuple | None = None  # the last finalboss line written
        self.progress_written: dict[str, tuple] = {}  # the last goal and checks lines written
        # DeathLink
        self.death_link = False
        self.mod_protocol = 0                 # the protocol the mod's `hello` line reported
        self.connected_at = 0.0               # when the Connected packet came, for stale death lines
        self.mod_deaths: list[tuple[int, str]] = []   # (when, cause) of party wipes the mod reported
        self.death_seen: set[str] = set()     # death lines already handled, so a resync sends none twice
        self.death_to_apply: tuple[str, str, float] | None = None   # (source, cause, queued at)
        self.last_death_sent = 0.0
        self.death_warned = False

    # -- files ------------------------------------------------------------------------------------

    def set_mod_folder(self, path: str) -> None:
        self.mod_folder = resolve_mod_folder(path)
        self.in_path = os.path.join(self.mod_folder, "ap_in.txt")
        self.out_path = os.path.join(self.mod_folder, "ap_out.txt")
        self.alive_path = os.path.join(self.mod_folder, "ap_alive.txt")
        self.death_path = os.path.join(self.mod_folder, DEATH_IN_FILE)

    def write_alive(self, now: float) -> None:
        """Round 116: the mod's title entry reads this to know the client is connected now. Before it,
        the ap_in.txt left by a closed client made the entry start the last seed's start."""
        if now - self.alive_written < ALIVE_SECONDS or not os.path.isdir(self.mod_folder):
            return
        with open(self.alive_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"{int(now)}\t{self.session_key}\n")
        self.alive_written = now

    def clear_alive(self) -> None:
        if self.alive_written:
            try:
                os.remove(self.alive_path)
            except FileNotFoundError:
                pass
        self.alive_written = 0.0

    # -- DeathLink --------------------------------------------------------------------------------

    def clear_death_file(self) -> None:
        """A DeathLink left in ap_death_in.txt by an earlier session must never reach the mod."""
        try:
            os.remove(self.death_path)
        except OSError:
            pass
        self.death_to_apply = None

    def write_death_config(self) -> None:
        """`cfg deathlink 0|1`, `cfg deathlink_mode death|doom|hp` and `cfg deathlink_hp <percent>`
        for the mod, each written again whenever it differs from the last one in the file
        (write_config skips a line already in the file, which would leave the mod with an older,
        different value). Nothing is written for a seed that never used DeathLink. Seeds from
        before round 182 have no mode: death."""
        if self.session_key is None or not os.path.isfile(self.in_path):
            return
        last: dict[str, str] = {}
        with open(self.in_path, encoding="utf-8") as f:
            for line in f.read().splitlines():
                fields = line.split("\t")
                if len(fields) >= 3 and fields[0] == "cfg" and fields[1].startswith("deathlink"):
                    last[fields[1]] = fields[2]
        if "deathlink" not in last and not self.death_link:
            return
        mode = DEATH_MODES.get(str(self.slot_data.get("death_link_mode", "death")), "death")
        wanted = {"deathlink": str(int(self.death_link)), "deathlink_mode": mode,
                  "deathlink_hp": str(int(self.slot_data.get("death_link_hp_loss", 30)))}
        for key, value in wanted.items():
            if last.get(key) != value:
                self.write_line("cfg", key, value)

    def on_deathlink(self, data: dict[str, Any]) -> None:
        """Another player's DeathLink: queue it for the mod. Our own is filtered by CommonContext."""
        super().on_deathlink(data)
        if not self.death_link or self.session_key is None:
            return
        source = clean(data.get("source") or "Someone")
        if source == self.player_names.get(self.slot):
            return
        cause = clean(data.get("cause") or "") or f"{source} died."
        self.death_to_apply = (source, cause, time.time())

    def flush_death(self) -> None:
        """Writes the queued DeathLink to ap_death_in.txt:

            <session key> TAB <sequence> TAB <unix time> TAB <source> TAB <cause>

        One line, rewritten for each DeathLink. The sequence only ever grows, so the mod acts on
        a line whose sequence is above the last one it saw. A failed write (the mod has the file
        open) is tried again on the next poll."""
        if self.death_to_apply is None or self.session_key is None or not os.path.isdir(self.mod_folder):
            return
        source, cause, queued = self.death_to_apply
        now = time.time()
        if now - queued > DEATH_QUEUE_SECONDS:
            logger.warning("A received DeathLink could not be written to the mod folder; dropped.")
            self.death_to_apply = None
            return
        line = "\t".join(clean(x) for x in (self.session_key, int(now * 1000), int(now), source, cause)) + "\n"
        with open(self.death_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(line)
        self.death_to_apply = None

    def note_mod_death(self, fields: list[str]) -> None:
        """A `death` line of ap_out.txt: death <sequence> TAB <unix time> TAB <cause>."""
        if len(fields) < 3 or not fields[2].isdigit():
            return
        key = f"{fields[1]}:{fields[2]}"
        if key in self.death_seen:
            return
        self.death_seen.add(key)
        when = int(fields[2])
        if when < self.connected_at - DEATH_STALE:
            return
        self.mod_deaths.append((when, clean(fields[3]) if len(fields) > 3 else ""))

    async def send_mod_deaths(self) -> None:
        """Sends the party wipes the mod reported. The mod reports none from a battle that a received
        DeathLink lost, which can be minutes after the client wrote it (a held one waits for a battle)."""
        deaths, self.mod_deaths = self.mod_deaths, []
        if not deaths or not self.death_link or self.slot is None:
            return
        _, cause = deaths[0]
        now = time.time()
        if now - self.last_death_sent < DEATH_SEND_GAP:
            return
        name = self.player_names.get(self.slot, f"player {self.slot}")
        await self.send_death(cause or f"{name}'s party was wiped out.")
        self.last_death_sent = now

    def check_death_support(self) -> None:
        if (self.death_link and not self.death_warned and self.mod_version is not None
                and self.mod_protocol < DEATH_PROTOCOL):
            self.death_warned = True
            logger.warning(f"DeathLink is on, but the FFRArchipelago mod reports protocol {self.mod_protocol} "
                           f"and DeathLink needs {DEATH_PROTOCOL}. Update the mod, or the game will not "
                           f"send or apply DeathLinks.")

    def write_line(self, *fields: Any) -> None:
        with open(self.in_path, "a", encoding="utf-8", newline="\n") as f:
            f.write("\t".join(clean(x) for x in fields) + "\n")

    def start_session(self) -> None:
        """Makes ap_in.txt belong to this seed and slot. A file for another session is replaced."""
        if not os.path.isdir(self.mod_folder):
            logger.error(f"Mod folder not found: {self.mod_folder}. Set it with /modfolder <path>.")
            return
        if not is_mod_folder(self.mod_folder):
            logger.warning(f"{self.mod_folder} has no Scripts/main.lua, so the mod will not see the client. "
                           f"Point /modfolder at the FFRArchipelago folder.")
        header = f"seed\t{self.session_key}"
        existing: list[str] = []
        if os.path.exists(self.in_path):
            with open(self.in_path, encoding="utf-8") as f:
                existing = f.read().splitlines()
        if existing and existing[0] == header:
            self.items_written = 0
            self.goal_announced = False
            self.scouts_written = False
            for line in existing:
                if line.startswith("item\t"):
                    self.items_written += 1
                elif line.startswith("scout\t"):
                    self.scouts_written = True
                elif line == GOAL_MESSAGE_LINE:
                    self.goal_announced = True
        else:
            if existing:
                logger.info("ap_in.txt belonged to another seed or slot; starting it over.")
            with open(self.in_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(header + "\n")
            self.write_line("cfg", "blank", 1)
            self.items_written = 0
            self.goal_announced = False
            self.scouts_written = False
        self.clear_death_file()
        # Record the client version for the mod's log.
        self.write_line("client", world_version(), world_build())
        # Round 128: the save cards name the server and the slot.
        if self.server_address:
            self.write_line("server", server_label(self.server_address))
        player = self.player_names.get(self.slot) if self.slot is not None else None
        if player or self.auth:
            self.write_line("player", player or self.auth)
        self.out_offset = 0
        self.out_scope = None
        self.out_head = b""

    def restore_session_file(self) -> bool:
        """Round 77: ap_in.txt deleted while connected (the user cleared it for a new seed with the
        client open) left the mod with no seed line, and its new game started without the seed.
        Writes the session again: seed, settings, every item from index 0, and the scouts."""
        if os.path.exists(self.in_path) or not os.path.isdir(self.mod_folder):
            return False
        logger.info("ap_in.txt was deleted; writing this seed's session to it again.")
        self.start_session()
        self.write_config(self.slot_data)
        self.write_death_config()
        self.lock_written = None
        self.progress_written = {}
        self.scout_locations()
        return True

    def write_config(self, slot_data: dict) -> None:
        """The seed's start settings, for the mod's next Archipelago new game. Written once."""
        if self.session_key is None or not os.path.isdir(self.mod_folder):
            return
        wanted = [("cfg", "openworld", int(bool(slot_data.get("open_world"))))]
        wanted.append(("cfg", "shinies", int(bool(slot_data.get("include_shinies")))))
        wanted.append(("cfg", "crystals", int(bool(slot_data.get("include_crystals")))))
        wanted.append(("cfg", "shards", int(bool(slot_data.get("include_tablet_shards")))))
        wanted.append(("cfg", "bosses", int(bool(slot_data.get("include_bosses")))))
        # Legacy seeds without this option started with the Chocobo.
        wanted.append(("cfg", "chocobo", int(bool(slot_data.get("start_with_chocobo", True)))))
        wanted.append(("cfg", "radar", int(bool(slot_data.get("include_radar_treasures")))))
        wanted.append(("cfg", "quests", int(bool(slot_data.get("include_side_quests")))))
        # Round 218: Chloe's weapon event became a location after v1.1.4. In an older seed she keeps
        # her Ancient Bow, so ask the server's own location list, not the side quests' option.
        wanted.append(("cfg", "chloe", int(LOCATION_KEY_TO_ID["quest:100"] in self.server_locations)))
        # Round 219: Umbra too. In an older seed he does not stand in the Wandering Lands.
        wanted.append(("cfg", "umbra", int(LOCATION_KEY_TO_ID["boss:9049"] in self.server_locations)))
        wanted.append(("cfg", "gifts", int(bool(slot_data.get("npc_gifts")))))
        wanted.append(("cfg", "quest2", int(bool(slot_data.get("quest_second_rewards")))))
        wanted.append(("cfg", "adamantite", int(bool(slot_data.get("adamantite_chests")))))
        wanted.append(("cfg", "hidequests", int(bool(slot_data.get("hide_quest_rewards")))))
        wanted.append(("cfg", "forge", int(bool(slot_data.get("include_aileens_forge")))))
        wanted.append(("cfg", "arena", int(slot_data.get("arena_ranks", 0))))
        wanted.append(("cfg", "arms", int(bool(slot_data.get("include_chamber_of_arms")))))
        wanted.append(("cfg", "espers", int(bool(slot_data.get("espers", slot_data.get("include_espers"))))))
        wanted.append(("cfg", "esperitems", int(bool(slot_data.get("shuffle_summons", slot_data.get("esper_items"))))))
        wanted.append(("cfg", "ships", int(bool(slot_data.get("include_merchant_ships")))))
        wanted.append(("cfg", "shops", int(bool(slot_data.get("shopsanity")))))
        # Round 163: older seeds restocked, at the slot's own price.
        wanted.append(("cfg", "restock", int(bool(slot_data.get("restock_shop", True)))))
        prices = slot_data.get("shop_prices") or {}
        if prices:
            wanted.append(("cfg", "shopprices", ",".join(f"{key.removeprefix('shop:')}={price}"
                                                         for key, price in sorted(prices.items()))))
        # Legacy seeds without this option shuffled the key items (the option's default).
        wanted.append(("cfg", "keyitems", int(bool(slot_data.get("shuffle_key_items", True)))))
        # Round 131: for the welcome window. Both options default on, as in legacy seeds.
        wanted.append(("cfg", "partymembers", int(bool(slot_data.get("shuffle_party_members", True)))))
        wanted.append(("cfg", "visions", int(bool(slot_data.get("shuffle_visions", True)))))
        # Round 189 (idea 28): shuffled party skills. Older seeds have none.
        wanted.append(("cfg", "skills", int(slot_data.get("shuffle_party_skills", 0))))
        wanted.append(("cfg", "skillcutoff", int(slot_data.get("party_skill_level_cutoff", 0))))
        wanted.append(("cfg", "skillitems", int(slot_data.get("party_skill_items", 0))))
        # Round 191 (idea 28, chaos): the skill dealt to each slot, "unit:slot skill=dealt skill".
        deal = slot_data.get("party_skill_deal") or {}
        if deal:
            wanted.append(("cfg", "skilldeal", ",".join(f"{key.removeprefix('skill:')}={skill}"
                                                        for key, skill in sorted(deal.items()))))
        # Round 198 (idea 28): Vision awakening shuffled (1 vanilla, 2 chaos). Older seeds have none.
        wanted.append(("cfg", "awaken", int(slot_data.get("shuffle_vision_awakening", 0))))
        # Round 201 (chaos): each Vision's dealt skills, "vision=level 0 skills/level 1/level 2/level 3",
        # each level's skills in slot order, joined by dots.
        vision_deal = slot_data.get("vision_skill_deal") or {}
        if vision_deal:
            wanted.append(("cfg", "awakendeal", ",".join(
                f"{vision}=" + "/".join(".".join(map(str, row)) for row in rows)
                for vision, rows in sorted(vision_deal.items(), key=lambda kv: int(kv[0])))))
        # Round 206 (idea 28): Mastery Ranks shuffled, earned by each member on their own or by any of
        # them, up to a rank. Older seeds have none.
        wanted.append(("cfg", "ranks", int(slot_data.get("shuffle_mastery_ranks", 0))))
        wanted.append(("cfg", "rankeach", int(slot_data.get("mastery_rank_checks", 0))))
        wanted.append(("cfg", "rankcutoff", int(slot_data.get("mastery_rank_cutoff", 0))))
        # Round 211 (chaos): each Vision's dealt rank skills, "vision=rank:skill.rank:skill".
        rank_deal = slot_data.get("mastery_rank_deal") or {}
        if rank_deal:
            wanted.append(("cfg", "rankdeal", ",".join(
                f"{vision}=" + ".".join(f"{rank}:{skill}" for rank, skill in sorted(ranks.items(), key=lambda kv: int(kv[0])))
                for vision, ranks in sorted(rank_deal.items(), key=lambda kv: int(kv[0])))))
        # Round 226 (idea 30): Librasanity and who has Libra (0 everyone, 1 an item, 2 as in the game),
        # or a start with every enemy scanned. Older seeds have neither.
        wanted.append(("cfg", "librasanity", int(bool(slot_data.get("librasanity")))))
        wanted.append(("cfg", "libra", int(slot_data.get("librasanity_libra", 0))))
        wanted.append(("cfg", "scanned", int(bool(slot_data.get("enemies_scanned")))))
        # Legacy seeds without this option started in the airship.
        wanted.append(("cfg", "airship", int(bool(slot_data.get("start_with_airship", True)))))
        if "starting_gil" in slot_data:
            wanted.append(("cfg", "startgil", int(slot_data["starting_gil"])))
        if slot_data.get("starting_continent"):
            wanted.append(("cfg", "continent", str(slot_data["starting_continent"]).lower()))
        # Round 193 (idea 9): the music shuffle's seed. Nothing is written for a seed without it.
        # Round 195: the mode, every_area or per_track (round 193's seeds sent True: per_track).
        music = slot_data.get("music_shuffle")
        if music and music != "off" and int(slot_data.get("music_seed", 0)):
            wanted.append(("cfg", "music_mode", "area" if music == "every_area" else "track"))
            wanted.append(("cfg", "music", int(slot_data["music_seed"])))
        party = slot_data.get("starting_party") or []
        if party:
            wanted.append(("cfg", "party", ",".join(str(unit) for unit in party)))
        with open(self.in_path, encoding="utf-8") as f:
            existing = set(f.read().splitlines())
        for fields in wanted:
            if "\t".join(clean(x) for x in fields) not in existing:
                self.write_line(*fields)

    def write_new_items(self) -> None:
        if self.session_key is None or not os.path.isdir(self.mod_folder):
            return
        # The server may resend the whole list (index 0); lines already written stay valid.
        if len(self.items_received) <= self.items_written:
            return
        new = self.items_received[self.items_written:]
        earlier = self.items_received[:self.items_written]
        shards = sum(1 for item in earlier if item.item == SHARD_ITEM)
        members, visions, fragments = self.lock_holdings(earlier)
        need_members, need_visions, need_fragments = self.lock_needs
        for index, item in enumerate(new, start=self.items_written):
            info = ITEMS.get(item.item)
            if info is None:
                logger.warning(f"Unknown item id {item.item}; skipped")
                self.write_line("msg", f"Unknown Archipelago item {item.item}")
                continue
            sender = self.player_names.get(item.player, f"player {item.player}")
            name = info["name"]
            if item.item == SHARD_ITEM and self.goal_kind == SHARD_GOAL:
                shards += 1
                name = with_count(name, shards, self.shards_needed)
            elif item.item == FRAGMENT_ITEM:
                fragments += 1
                name = with_count(name, fragments, need_fragments)
            # Party members and visions show a count only when the final boss lock asks for them.
            elif info["category"] == "party" and need_members:
                members.add(info["game_id"])
                name = with_count(name, len(members), need_members)
            elif info["category"] == "vision" and need_visions:
                visions.add(info["game_id"])
                name = with_count(name, len(visions), need_visions)
            label = name if item.player == self.slot else f"{name} from {sender}"
            # Round 89 (the user): the item's classification and its name in the label, so the
            # mod can colour the name as Archipelago does. Round 98: the server sends its own items
            # (the start inventory, !getitem) with no classification; ours is in the item's category.
            flags = item.flags if item.location >= 0 else CLASSIFICATIONS[info["category"]].as_flag()
            self.write_line("item", index, info["kind"], info["game_id"], info["count"], label, flags, name)
        self.items_written = len(self.items_received)

    def lock_holdings(self, received: list[NetworkItem]) -> tuple[set[int], set[int], int]:
        """Party members held (the starting party and every member received), the visions and the
        number of Crystal Fragments in `received`."""
        members = set(self.starting_party)
        visions = set()
        for item in received:
            info = ITEMS.get(item.item)
            if info and info["category"] == "party":
                members.add(info["game_id"])
            elif info and info["category"] == "vision":
                visions.add(info["game_id"])
        fragments = sum(1 for item in received if item.item == FRAGMENT_ITEM)
        return members, visions, fragments

    def lock_counts(self) -> tuple[int, int, int]:
        members, visions, fragments = self.lock_holdings(self.items_received)
        return len(members), len(visions), fragments

    def write_lock(self) -> None:
        """Send final-boss lock progress to the mod whenever the counts change."""
        if self.session_key is None or not os.path.isdir(self.mod_folder):
            return
        characters, visions, fragments = self.lock_counts()
        line = (characters, self.lock_needs[0], visions, self.lock_needs[1], fragments, self.lock_needs[2])
        if line != self.lock_written:
            self.write_line("cfg", "finalboss", *line)
            self.lock_written = line

    def write_progress(self) -> None:
        """The goal and the checks done, for the mod's Archipelago page, whenever they change."""
        if self.session_key is None or not os.path.isdir(self.mod_folder):
            return
        done = len(self.checked_locations)
        lines = [("cfg", "goal", self.goal_kind, self.shards_received(), self.shards_needed),
                 ("cfg", "checks", done, done + len(self.missing_locations))]
        for line in lines:
            if line != self.progress_written.get(line[1]):
                self.write_line(*line)
                self.progress_written[line[1]] = line

    def shards_received(self) -> int:
        return sum(1 for item in self.items_received if item.item == SHARD_ITEM)

    def goal_reached(self) -> bool:
        if self.goal_kind == SHARD_GOAL:
            return self.shards_received() >= self.shards_needed
        if self.goal_kind == FINAL_GOAL:
            return FINAL_BATTLE in self.battles_won or self.max_story >= ENDING_STORY
        return self.max_story >= self.goal        # legacy story-checkpoint goal

    def goal_text(self) -> str:
        if self.goal_kind == SHARD_GOAL:
            return f"{self.shards_needed} Tablet Shards ({self.shards_received()} so far)"
        if self.goal_kind == FINAL_GOAL:
            return "the last battle, Rain against Sol"
        return f"story checkpoint {self.goal}"

    def read_new_output(self) -> tuple[set[int], int | None]:
        """New checks and the highest story counter in ap_out.txt for this session."""
        checks: set[int] = set()
        story: int | None = None
        if not os.path.exists(self.out_path):
            return checks, story
        size = os.path.getsize(self.out_path)
        with open(self.out_path, "rb") as f:
            head = out_file_head(f.read(OUT_HEAD_BYTES))
            # The mod starts the file over for a new session. Round 83: a size check alone missed
            # it. The client read the old seed's short file, and the new one was longer by its
            # next poll, so the new seed line was skipped and every check after it was dropped.
            if size < self.out_offset or (self.out_head and head != self.out_head):
                self.out_offset, self.out_scope = 0, None
                self.death_seen.clear()      # a new file numbers its deaths again
            self.out_head = head
            f.seek(self.out_offset)
            data = f.read()
        end = data.rfind(b"\n") + 1
        self.out_offset += end
        for raw in data[:end].decode("utf-8", "replace").splitlines():
            fields = raw.rstrip("\r").split("\t")
            if len(fields) < 2:
                continue
            kind, val = fields[0], fields[1]
            if kind == "hello":
                self.mod_version = val
                self.mod_protocol = int(fields[2]) if len(fields) > 2 and fields[2].isdigit() else 0
            elif kind == "seed":
                self.out_scope = val
            elif self.out_scope != self.session_key or self.session_key is None:
                continue
            elif kind == "check":
                location = LOCATION_KEY_TO_ID.get(val)
                if location is not None:
                    checks.add(location)
            elif kind == "story" and val.lstrip("-").isdigit():
                story = max(story or 0, int(val))
            elif kind == "won" and val.isdigit():
                self.battles_won.add(int(val))
            elif kind == "death":
                self.note_mod_death(fields)
            elif kind == "where":
                self.note_where(fields)
            elif kind == "stars":
                self.note_stars(val)
        return checks, story

    def note_where(self, fields: list[str]) -> None:
        """The mod's `where <map> <x> <y> <z>` line: the player's map and position, for trackers."""
        try:
            self.where = tuple(int(float(v)) for v in fields[1:5])
        except ValueError:
            return
        if len(self.where) != 4:
            self.where = None

    def note_stars(self, val: str) -> None:
        """The mod's `stars <vision>=<n>,...` line: each owned Vision's stars, `-` for none."""
        stars: dict[str, int] = {}
        for part in val.split(","):
            vision, _, n = part.partition("=")
            if vision.isdigit() and n.isdigit():
                stars[vision] = min(int(n), 3)
        self.stars = stars

    def where_key(self) -> str:
        """The data storage key a tracker (the PopTracker pack) reads to follow the player's map."""
        return f"ffr_where_{self.team}_{self.slot}"

    async def send_where(self) -> bool:
        """Put the player's map and position in data storage when they changed. True if sent."""
        if self.where is None or self.where == self.where_sent or self.slot is None:
            return False
        map_id, x, y, z = self.where
        await self.send_msgs([{"cmd": "Set", "key": self.where_key(), "default": {}, "want_reply": False,
                               "operations": [{"operation": "replace",
                                               "value": {"map": map_id, "x": x, "y": y, "z": z}}]}])
        self.where_sent = self.where
        return True

    async def send_stars(self) -> bool:
        """Put the Visions' stars in data storage (ffr_stars_<team>_<slot>) when they changed."""
        if self.stars is None or self.stars == self.stars_sent or self.slot is None:
            return False
        await self.send_msgs([{"cmd": "Set", "key": f"ffr_stars_{self.team}_{self.slot}", "default": {},
                               "want_reply": False,
                               "operations": [{"operation": "replace", "value": dict(self.stars)}]}])
        self.stars_sent = dict(self.stars)
        return True

    def write_scouts(self, items: list) -> int:
        """A Base64-encoded `scout` line per location of this slot: what it holds and for whom.

            scout <base64(location key \t item name \t player name \t flags \t own: 1 or 0)>
        """
        if self.session_key is None or not os.path.isdir(self.mod_folder):
            return 0
        written = 0
        for raw in items:
            item = raw if isinstance(raw, NetworkItem) else NetworkItem(*raw)
            key = LOCATION_ID_TO_KEY.get(item.location)
            if key is None:
                continue
            name = self.item_names.lookup_in_slot(item.item, item.player)
            player = self.player_names.get(item.player, f"player {item.player}")
            self.write_line("scout", encode_scout(key, name, player, item.flags, int(item.player == self.slot)))
            written += 1
        if written:
            self.scouts_written = True
        return written

    def scout_locations(self) -> None:
        """Ask the server what this slot's locations hold, without making hints, once per session."""
        if self.scouts_written or self.session_key is None:
            return
        locations = sorted(set(self.server_locations) & set(LOCATION_ID_TO_KEY))
        if locations:
            asyncio.create_task(self.send_msgs([{"cmd": "LocationScouts", "locations": locations,
                                                 "create_as_hint": 0}]))

    # -- server -----------------------------------------------------------------------------------

    async def server_auth(self, password_requested: bool = False) -> None:
        if password_requested and not self.password:
            await super().server_auth(password_requested)
        await self.get_username()
        await self.send_connect()

    def on_package(self, cmd: str, args: dict) -> None:
        if cmd == "RoomInfo":
            self.room_seed_name = args.get("seed_name")
        elif cmd == "Connected":
            slot_data = args.get("slot_data") or {}
            self.slot_data = slot_data
            self.goal = int(slot_data.get("goal_story_checkpoint", 8050))
            self.goal_kind = str(slot_data.get("goal", "story_checkpoint"))    # default for legacy seeds without "goal"
            self.shards_needed = int(slot_data.get("tablet_shards_required", 99))
            self.starting_party = [int(unit) for unit in slot_data.get("starting_party") or []]
            self.lock_needs = (int(slot_data.get("final_boss_characters", 0)), int(slot_data.get("final_boss_visions", 0)),
                               int(slot_data.get("final_boss_fragments", 0)))
            self.lock_written = None
            self.progress_written = {}
            self.death_link = bool(slot_data.get("death_link"))
            self.connected_at = time.time()
            self.death_warned = False
            # Round 74: the version stays the same between releases, so a seed made with another
            # test build of the apworld is told apart by its build.
            seed_build = slot_data.get("world_build")
            if seed_build and seed_build != world_build():
                logger.warning(f"This seed was made with apworld build {seed_build}, and this client is build "
                               f"{world_build()}. Use the same .apworld for both, or generate the seed again.")
            # AP 0.6.7 leaves seed_name unset, so fall back to the captured RoomInfo name.
            seed = getattr(self, "server_seed_name", None) or self.room_seed_name or self.seed_name
            if not seed:
                # Without a seed name every seed would share one session key, and the mod would
                # skip a new seed's items as already applied. Stay off the bridge instead.
                self.session_key = None
                logger.error("The server sent no seed name, so the game is not connected. Reconnect to try again.")
                return
            self.session_key = f"{seed}:{self.team}:{self.slot}"
            self.max_story = 0
            self.battles_won = set()
            self.where_sent = None                 # a reconnect puts the last position in data storage again
            self.stars_sent = None
            self.start_session()
            self.write_config(slot_data)
            self.write_death_config()
            Utils.async_start(self.update_death_link(self.death_link), name="DeathLink tag")
            self.scout_locations()
            logger.info(f"Goal: {self.goal_text()}. Mod folder: {self.mod_folder}")
        elif cmd == "LocationInfo":
            self.write_scouts(args.get("locations") or [])
        elif cmd == "PrintJSON" and args.get("type") == "ItemSend" and self.slot is not None:
            item, receiver = args.get("item"), args.get("receiving")
            if item is not None and item.player == self.slot and receiver != self.slot:
                name = self.item_names.lookup_in_slot(item.item, receiver)
                self.write_line("msg", f"Sent {name} to {self.player_names.get(receiver, receiver)}", name, item.flags)
        # Universal Tracker builds its view here; CommonContext's is empty. After ours, so a tracker
        # error never keeps the game's files from being written.
        super().on_package(cmd, args)

    def reset_server_state(self) -> None:
        super().reset_server_state()
        self.session_key = None
        self.clear_alive()
        self.clear_death_file()
        self.room_seed_name = None

    def make_gui(self):
        ui = super().make_gui()
        ui.base_title = "Archipelago Final Fantasy Resonance Client"
        return ui


async def game_loop(ctx: FFResonanceContext) -> None:
    while not ctx.exit_event.is_set():
        try:
            if ctx.session_key is not None and ctx.slot is not None:
                ctx.write_alive(time.time())
                ctx.restore_session_file()
                ctx.write_new_items()
                ctx.write_lock()
                ctx.write_progress()
                checks, story = ctx.read_new_output()
                ctx.check_death_support()
                ctx.flush_death()
                await ctx.send_mod_deaths()
                await ctx.send_where()
                await ctx.send_stars()
                if checks:
                    sent = await ctx.check_locations(checks)
                    # if sent:
                    #     logger.info(f"Sent {len(sent)} check(s)") #enable if you want check confirmation in client
                if story is not None and story > ctx.max_story:
                    ctx.max_story = story
                if not ctx.finished_game and ctx.goal_reached():
                    await ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
                    ctx.finished_game = True
                    logger.info(f"Goal complete: {ctx.goal_text()}")
                    if not ctx.goal_announced:
                        ctx.write_line("msg", GOAL_MESSAGE)
                        ctx.goal_announced = True
            else:
                ctx.clear_alive()
        except OSError as e:
            logger.warning(f"Bridge file error: {e}")
        await asyncio.sleep(POLL_SECONDS)
    ctx.clear_alive()


MOD_IN_LIBRARY = os.path.join("steamapps", "common", "FINAL FANTASY RESONANCE", "FFRS", "Binaries", "Win64",
                              "ue4ss", "Mods", "FFRArchipelago")


def is_mod_folder(path: str) -> bool:
    return os.path.isfile(os.path.join(path, "Scripts", "main.lua"))


def resolve_mod_folder(path: str) -> str:
    """The FFRArchipelago folder, given that folder or the UE4SS Mods folder that holds it."""
    path = os.path.abspath(os.path.expanduser(path))
    inner = os.path.join(path, "FFRArchipelago")
    if not is_mod_folder(path) and is_mod_folder(inner):
        return inner
    return path


def steam_mod_folders() -> list[str]:
    """The FFRArchipelago folder in each Steam library that has one, read from Steam's library list."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam = winreg.QueryValueEx(key, "SteamPath")[0]
        with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8") as f:
            vdf = f.read()
    except (ImportError, OSError):  # not Windows, or no Steam install
        return []
    return library_mod_folders(steam, vdf)


def library_mod_folders(steam: str, vdf: str) -> list[str]:
    # The vdf escapes backslashes: "path"		"D:\\SteamLibrary"
    libraries = [steam] + [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', vdf)]
    # Steam's own folder is usually in the list too, spelled differently.
    unique = dict.fromkeys(os.path.normcase(os.path.normpath(lib)) for lib in libraries)
    return [folder for folder in (os.path.join(lib, MOD_IN_LIBRARY) for lib in unique) if is_mod_folder(folder)]


def default_mod_folder() -> str:
    """host.yaml's mod folder. When the mod is not there, the first Steam library that has it."""
    try:
        from .world import FFResonanceWorld
        configured = str(FFResonanceWorld.settings.mod_folder)
    except Exception:  # settings unavailable (e.g. no host.yaml yet)
        configured = os.path.join(".", "FFRArchipelago")
    if is_mod_folder(resolve_mod_folder(configured)):
        return configured
    found = steam_mod_folders()
    if found:
        logger.info(f"No mod in {configured} (host.yaml). Found it in a Steam library: {found[0]}")
        return found[0]
    return configured


def launch_client(*args: str) -> None:
    Utils.init_logging("FFResonanceClient", exception_logger="Client")

    async def main(parsed) -> None:
        ctx = FFResonanceContext(parsed.connect, parsed.password, parsed.modfolder or default_mod_folder())
        logger.info(f"Final Fantasy Resonance client, world version {world_version()} (build {world_build()})")
        if parsed.name:
            ctx.auth = parsed.name
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
        if TRACKER:
            ctx.run_generator()
            logger.info("Universal Tracker found: its Tracker tab is in this window.")
        if gui_enabled and not getattr(parsed, "nogui", False):
            ctx.run_gui()
        ctx.run_cli()
        loop_task = asyncio.create_task(game_loop(ctx), name="FFResonance bridge")
        await ctx.exit_event.wait()
        ctx.server_address = None
        await loop_task
        await ctx.shutdown()

    parser = get_base_parser(description="Final Fantasy Resonance client")
    parser.add_argument("--name", default=None, help="Slot name to connect as.")
    parser.add_argument("--modfolder", default=None, help="The FFRArchipelago mod folder.")
    parser.add_argument("url", nargs="?", help="Archipelago connection url")
    parsed = handle_url_arg(parser.parse_args(args), parser=parser)

    import colorama
    colorama.just_fix_windows_console()
    asyncio.run(main(parsed))
    colorama.deinit()


if __name__ == "__main__":
    launch_client(*sys.argv[1:])
