"""Finding the way (kit.nav, and walk_to on it) in simulated levels (tests/navsim.py: simulated time, no engine)."""

import math
import random
import time

import navsim
import pytest

from autopilot.kit import walk_to
from autopilot.kit.geom import Vec
from autopilot.kit.nav import NavMap, nav_of

Z = navsim.HALF_HEIGHT


def look(world, turns=range(-180, 180, 10), reach=1500):
    """A sonar look in the simulated level, as the plugin answers it."""
    view = world.request("view", {"sonar": True, "sonar_turns": list(turns), "sonar_reach": reach})
    return view["body"]["sonar"]["ways"]


def test_map_marks_a_wall_and_plans_round_it():
    world = navsim.World(walls=[(500, -1500, 560, 1500)])
    nav = NavMap()
    nav.observe(world.pos, world.yaw, look(world), t=1.0)
    goal = Vec(1100, 0, Z)
    assert not nav.line_free(world.pos, goal, Z)
    way = nav.plan(world.pos, goal, 100, Z)
    assert way and len(way) >= 2, "a way with a corner, not straight through"
    assert not nav.way_blocked(world.pos, way, Z)
    # (what one look felt is crossed nowhere near the middle, where it felt the wall closely)
    assert all(abs(p.y) > 150 for p in way[:-1])


def test_a_sweep_through_a_cell_opens_it_again():
    nav = NavMap()
    at = Vec(0, 0, Z)
    nav.observe(at, 0.0, [{"turn": 0, "clear": 300, "by": "wall", "normal": {"X": -1, "Y": 0}}], t=1.0)
    assert nav.blocked(Vec(325, 0, Z), Z)
    nav.observe(at, 0.0, [{"turn": 0, "clear": 1000, "by": "reach"}], t=2.0)  # (a door opened)
    assert not nav.blocked(Vec(325, 0, Z), Z)


def test_a_sweep_through_a_cell_opens_it_even_where_it_was_found_solid():
    nav = NavMap()
    at = Vec(0, 0, Z)
    wall = {"turn": 0, "by": "wall", "normal": {"X": -1, "Y": 0}}
    cell = Vec(337, 0, Z)
    nav.observe(at, 0.0, [dict(wall, clear=300)], t=1.0)  # (solid behind the hit, in the cell)
    nav.observe(at, 0.0, [dict(wall, clear=325)], t=1.5)  # (a sweep at another angle stopped in it: hit there too)
    key = nav.key(cell)
    assert key in nav.hits and key in nav.solid and nav.blocked(cell, Z)
    nav.observe(at, 0.0, [{"turn": 0, "clear": 1000, "by": "reach"}], t=5.0)  # (a door opened)
    assert not nav.blocked(cell, Z)
    assert nav.line_free(at, Vec(900, 0, Z), Z)
    nav.observe(at, 0.0, [dict(wall, clear=325)], t=8.0)  # (and closed again)
    assert nav.blocked(cell, Z)
    # (one look both through its middle and stopped in it, where it was found solid: it grazed the thing's edge, which
    # is still there)
    nav = NavMap()
    nav.observe(at, 0.0, [dict(wall, clear=300)], t=1.0)
    nav.observe(at, 0.0, [{"turn": 0, "clear": 1000, "by": "reach"}], t=2.0)
    nav.observe(at, 0.0, [dict(wall, clear=325)], t=2.0)
    assert nav.blocked(cell, Z)


def test_walk_to_goes_through_a_door_it_felt_closed_once_it_opens():
    # (a door 150 wide in a long wall, the other way round it 1500 off: walking along the closed door feels it from
    # every side, hits in cells it found solid before; once it opens the next walk goes through it, not round)
    door = (600, -75, 640, 75)
    walls = [(600, -3000, 640, -75), (600, 75, 640, 1500), (600, 1700, 640, 3000)]
    world = navsim.World(walls=walls + [door], start=(450, -500))
    game = world.game()
    felt, _ = world.run(walk_to(game, Vec(450, 500, Z), within=60, timeout=20), limit=25)
    assert felt is not None and felt.ok, felt
    world.walls = walls
    world.pos, world.yaw, world.travelled = Vec(0, 0, Z), 0.0, 0.0
    target = Vec(1200, 0, Z)
    res, _ = world.run(walk_to(game, target, within=100, timeout=40), limit=45)
    assert res is not None and res.ok, res
    best = shortest(navsim.World(walls=walls), Vec(0, 0, Z), target, 100)
    assert world.travelled < 1.35 * best + 300, (round(world.travelled), round(best))


def test_marks_belong_to_their_floor():
    nav = NavMap()
    nav.observe(Vec(0, 0, Z), 0.0, [{"turn": 0, "clear": 300, "by": "wall"}], t=1.0, feet=0.0)
    assert nav.blocked(Vec(325, 0, 0), 0.0)
    assert not nav.blocked(Vec(325, 0, 0), 400.0)  # (the floor above: its own walls)


def shortest(world, start, target, within):
    """The length of the way A* plans on a map that knows the whole level already (every cell the body's middle can't
    be in marked hit): what a walk with a perfect map would walk."""
    nav = NavMap()
    xs = [x for w in world.walls + world.pits for x in (w[0], w[2])] + [start.x, target.x]
    ys = [y for w in world.walls + world.pits for y in (w[1], w[3])] + [start.y, target.y]
    c = nav.cell
    for i in range(int(min(xs) // c) - 8, int(max(xs) // c) + 8):
        for j in range(int(min(ys) // c) - 8, int(max(ys) // c) + 8):
            x, y = (i + 0.5) * c, (j + 0.5) * c
            if world._inside(x, y) or world._in_pit(x, y):
                nav.hits[(i, j, nav._k(Z))] = 0.0
    way = nav.plan(start, target, within, Z, margin=5000)
    return sum(a.dist2d(b) for a, b in zip([start] + way, way))


@pytest.mark.parametrize("name", ["open field", "wide wall", "very wide wall", "dead end", "room door far side",
                                  "zigzag", "wall with a gap", "pit", "pillars", "narrow door"])
def test_walk_to_finds_its_way(name):
    kw, target, within = next((kw, t, w) for n, kw, t, w in navsim.levels() if n == name)
    world = navsim.World(**kw)
    res, seconds = world.run(walk_to(world.game(), target, within=within, timeout=40), limit=45)
    assert res is not None and res.ok, (name, res)
    assert not world.fell
    best = shortest(navsim.World(**kw), Vec(0, 0, Z), target, within)
    # (within a third of the way a perfect map would walk; a room whose door is round its far side must be walked
    # round to find it)
    bound = 2.5 if name == "room door far side" else 1.35
    assert world.travelled < bound * best + 300, (name, round(world.travelled), round(best))


def test_walk_to_straight_across_open_floor_is_as_quick_as_before():
    world = navsim.World()
    res, seconds = world.run(walk_to(world.game(), Vec(2000, 300, Z), within=100, timeout=20))
    assert res.ok and res.data["replans"] == 0
    assert seconds < 2000 / world.speed + 0.8


def test_walk_to_gives_up_on_a_target_it_cant_get_to():
    kw, target, within = next((kw, t, w) for n, kw, t, w in navsim.levels() if n == "closed room")
    world = navsim.World(**kw)
    res, seconds = world.run(walk_to(world.game(), target, within=within, timeout=30), limit=35)
    assert res is not None and not res.ok
    assert res.why in ("stuck", "walk timed out")


def test_walk_to_remembers_the_level_for_the_next_walk():
    kw, target, within = next((kw, t, w) for n, kw, t, w in navsim.levels() if n == "dead end")
    world = navsim.World(**kw)
    game = world.game()
    first, t1 = world.run(walk_to(game, target, within=within, timeout=40), limit=45)
    world.pos, world.yaw = Vec(0, 0, Z), 0.0  # (back to the start, the level not started over)
    second, t2 = world.run(walk_to(game, target, within=within, timeout=40), limit=45)
    assert first.ok and second.ok
    assert t2 < t1


def restarts_like_a_level(world, reset):
    """The simulated level starts over on a session request (game.restart()): reset() puts it back as it began, and the
    player at the start."""
    real = world.request

    def request(op, args=None, timeout=None):
        if op == "session":
            reset()
            world.pos, world.yaw = Vec(0, 0, Z), 0.0
        return real(op, args, timeout)

    world.request = request


def test_a_restart_forgets_the_map_as_the_level_is_back_as_it_began():
    # A crate pushed into a corridor (game.set) shuts the short way: the walk goes round by a far gap. The restart puts
    # the crate back where it began, out of the corridor. Kept, the map still had the corridor shut where the sonar
    # can't see from the start, and the next walk went the long way round again (5800 cm, 20 plans, not 3400)
    walls = [(500, -3000, 560, -150), (500, 150, 560, 2000), (500, 2300, 560, 3000),  # a wall with gaps at y 0, 2150
             (560, 150, 3000, 200), (560, -200, 3000, -150)]  # the corridor on from the first gap
    crate = (2500.0, -150.0, 2560.0, 150.0)
    world = navsim.World(walls=walls + [crate])
    game = world.game()
    target = Vec(3500, 0, Z)
    first, _ = world.run(walk_to(game, target, within=100, timeout=80), limit=85)
    assert first.ok and nav_of(game).hits
    restarts_like_a_level(world, lambda: world.walls.remove(crate))
    assert game.restart()
    nav = nav_of(game)
    assert not (nav.hits or nav.solid or nav.guesses or nav.passes or nav.lingered), "the map before the restart"
    world.travelled = 0.0
    second, _ = world.run(walk_to(game, target, within=100, timeout=60), limit=65)
    assert second.ok and second.data["replans"] == 0, second
    assert world.travelled < target.x, round(world.travelled)  # (straight down the corridor)


def test_a_restart_forgets_every_players_map():
    # Player 2 made before player 1 walked holds its own maps; made after, it shares player 1's
    world = navsim.World(walls=[(500, -300, 560, 300)])
    world.hello = {"project": "sim", "features": ["players"]}
    game = world.game()
    early = game.player(2)
    for g in (game, early):
        world.run(walk_to(g, Vec(1000, 0, Z), within=100, timeout=20), limit=25)
        world.pos, world.yaw = Vec(0, 0, Z), 0.0
    late = game.player(3)
    assert nav_of(early) is not nav_of(game) and nav_of(late) is nav_of(game)
    assert nav_of(game).hits and nav_of(early).hits
    restarts_like_a_level(world, lambda: None)
    assert game.restart()
    assert not (nav_of(game).hits or nav_of(early).hits or nav_of(late).hits)


def test_walk_to_through_random_clutter():
    arrived = 0
    for seed in range(12):
        kw, target = navsim.clutter(seed)
        world = navsim.World(**kw)
        res, _ = world.run(walk_to(world.game(), target, within=100, timeout=40), limit=45)
        arrived += bool(res is not None and res.ok)
    assert arrived == 12


def test_walk_to_never_walks_off_a_deep_drop():
    # (the target across a pit with no way round: the walk stops at its edge)
    world = navsim.World(pits=[(400, -5000, 900, 5000)])
    res, _ = world.run(walk_to(world.game(), Vec(1300, 0, Z), within=100, timeout=20), limit=25)
    assert res is not None and not res.ok
    assert not world.fell


def test_walk_to_gives_up_soon_when_the_view_wont_turn():
    # (the target behind the player and the mouse doing nothing: no waiting out the timeout)
    world = navsim.World(yaw=180.0, view_locked=True)
    res, seconds = world.run(walk_to(world.game(), Vec(1500, 0, Z), within=100, timeout=25), limit=30)
    assert res is not None and not res.ok
    assert "turn" in res.why
    assert seconds < 4.0


# -- a goal the map shows no way to (here inside another player's felt outline): the ~5 s pauses of the CircleEachOther
# replays, 26 Nov, were the tick thread inside nav.plan from _walk_on, which searched three boxes, then again ---------

def felt_body(goal, half=25.0):
    """A level with a body (another player, 50 wide) at goal, and a map that felt it with sonar from all round it, as
    walking round and round it does."""
    world = navsim.World(walls=[(goal.x - half, goal.y - half, goal.x + half, goal.y + half)])
    nav = NavMap()
    for n in range(12):
        a = math.radians(30 * n)
        world.pos = Vec(goal.x + 110 * math.cos(a), goal.y + 110 * math.sin(a), Z)
        world.yaw = (30 * n + 180) % 360
        nav.observe(world.pos, world.yaw, look(world), t=10.0 + 0.2 * n)
    return world, nav


def counting(nav):
    """Counts the cells looked up on nav's map (its blocked_key calls) in the list it returns."""
    real, looked = nav.blocked_key, []

    def counted(key):
        looked.append(key)
        return real(key)

    nav.blocked_key = counted
    return looked


def test_plan_gives_up_at_once_on_a_body_it_cant_get_near():
    goal = Vec(1000, 0, Z)
    _, nav = felt_body(goal)
    start = Vec(1400, 0, Z)
    looked = counting(nav)
    first = nav.plan(start, goal, 40, Z)
    n1 = len(looked)
    # (what _walk_on does next when no way is found: forget what may have moved, and plan again)
    nav.forget(12.5 - 5.0)
    nav.plan(start, goal, 40, Z)
    n2 = len(looked) - n1
    assert first is None, "no way to within 40 of a body's middle"
    # (the search looked through ~262,000 cells each time: ~3 s on the tick thread)
    assert n1 <= 5000 and n2 <= 5000, f"cells looked up: {n1} then {n2}"


def test_walk_to_a_body_it_cant_get_near_never_holds_a_tick():
    goal = Vec(400, 0, Z)
    world = navsim.World(walls=[(goal.x - 25, goal.y - 25, goal.x + 25, goal.y + 25)])
    game = world.game()
    looked = counting(nav_of(game))
    worst = {"cells": 0, "seconds": 0.0}

    def timed(gen):
        try:
            while True:
                n, t0 = len(looked), time.perf_counter()
                try:
                    next(gen)
                except StopIteration as s:
                    return s.value
                finally:
                    worst["cells"] = max(worst["cells"], len(looked) - n)
                    worst["seconds"] = max(worst["seconds"], time.perf_counter() - t0)
                # (the cells are the check; the seconds only catch a hold as long as the replays' ~5 s, on any CI)
                assert worst["cells"] <= 20000 and worst["seconds"] < 2.0, f"one tick of the walk: {worst}"
                yield
        finally:
            gen.close()

    res, _ = world.run(timed(walk_to(game, goal, within=40, timeout=6)), limit=8)
    assert res is not None and not res.ok, res  # (it can't get within 40 of the body's middle)
    assert worst["cells"] <= 20000, worst


def ring(gi, gj, r, shape):
    """The cells of a ring round (gi, gj): a square r out, or a diamond r steps out (its cells touch only at their
    corners, so only the no-corner-cutting rule closes it)."""
    if shape == "square":
        return sorted({c for d in range(-r, r + 1)
                       for c in ((gi + d, gj - r), (gi + d, gj + r), (gi - r, gj + d), (gi + r, gj + d))})
    return sorted({(gi + a, gj + s * (r - abs(a))) for a in range(-r, r + 1) for s in (1, -1)})


def test_walled_in_check_never_changes_the_way(monkeypatch):
    # Random maps of every mark (hits, solid, guesses, passes over them), some with a ring round the goal: closed (by
    # blocked marks only) or with one open gap (a guess, a hit a sweep went through since, a solid cell swept, one hit
    # too and swept later), square or diamond, the start outside it, inside it or on it. The plan with the check must
    # be the search's own.
    rnd = random.Random(7)
    cases, made = [], {"diamond": 0, "gap": 0, "inside": 0, "on ring": 0}
    blocked_kinds = ["hit", "solid", "hit, older pass", "hit, solid, pass"]
    open_kinds = ["guess", "hit, newer pass", "solid, pass", "hit, solid, later pass"]
    for _ in range(400):
        nav = NavMap()
        k = nav._k(Z)
        cell = lambda i, j: (i, j, k)
        rand = lambda: cell(rnd.randint(-5, 40), rnd.randint(-15, 15))
        for _ in range(rnd.randint(0, 120)):
            nav.hits[rand()] = 3.0
        for _ in range(rnd.randint(0, 40)):
            nav.solid[rand()] = 3.0
        for _ in range(rnd.randint(0, 40)):
            nav.guesses[rand()] = 3.0
        for _ in range(rnd.randint(0, 20)):
            nav.passes[rand()] = 0.0  # (older than the hits by more than HIT_OUTLIVES: a hit still blocks)
        goal = Vec(rnd.uniform(200, 800), rnd.uniform(-300, 300), Z)
        gi, gj, _ = nav.key(goal)
        start = Vec(0, 0, Z)
        if rnd.random() < 0.6:
            shape = "diamond" if rnd.random() < 0.4 else "square"
            r = rnd.randint(3, 6) if shape == "diamond" else rnd.randint(2, 6)
            cells = ring(gi, gj, r, shape)
            kinds = [rnd.choice(blocked_kinds) for _ in cells]
            if rnd.random() < 0.3:
                kinds[rnd.randrange(len(kinds))] = rnd.choice(open_kinds)
                made["gap"] += 1
            for (i, j), kind in zip(cells, kinds):
                key = cell(i, j)
                nav.guesses.pop(key, None)
                nav.passes.pop(key, None)
                nav.solid.pop(key, None)
                nav.hits.pop(key, None)
                if "hit" in kind:
                    nav.hits[key] = 3.0
                if "solid" in kind:
                    nav.solid[key] = 3.0
                if kind == "guess":
                    nav.guesses[key] = 3.0
                if "older pass" in kind:
                    nav.passes[key] = 0.0  # (blocked: the hit came after it)
                elif "later pass" in kind:
                    nav.passes[key] = 4.0  # (open: a sweep went through its middle after the hit, solid or not)
                elif "pass" in kind:
                    nav.passes[key] = 3.0  # (the same look as the hit: open, but not where it was found solid)
            made["diamond"] += shape == "diamond"
            where = rnd.random()
            if where < 0.25:  # (inside the ring)
                start = nav.center(gi + rnd.randint(-1, 1), gj + rnd.randint(-1, 1), Z)
                made["inside"] += 1
            elif where < 0.4:  # (on the ring: its cell counts open, a gap)
                start = nav.center(*rnd.choice(cells), Z)
                made["on ring"] += 1
        cases.append((nav, start, goal, rnd.choice([40, 40, 100, 200])))
    walled = [bool(nav.walled_in(s, g, w, Z)) for nav, s, g, w in cases]
    way = lambda w: None if w is None else [(p.x, p.y, p.z) for p in w]
    checked = [way(nav.plan(s, g, w, Z, margin=300)) for nav, s, g, w in cases]
    monkeypatch.setattr(NavMap, "walled_in", lambda self, *a: False)
    searched = [way(nav.plan(s, g, w, Z, margin=300)) for nav, s, g, w in cases]
    assert checked == searched
    assert all(w is None for w, x in zip(searched, walled) if x)  # (walled in: the search found none either)
    # (every kind of case was made, and the check had walled-in goals to decide, not only open ones)
    assert min(made.values()) >= 10, made
    assert sum(walled) >= 30, sum(walled)


# -- a goal on a higher floor (navsim's blocks and ramps: the view's ways_up, the trace op) ------------------------

def climb_to(world, goal, within=120, timeout=40):
    res, seconds = world.run(walk_to(world.game(), goal, within=within, timeout=timeout), limit=timeout + 5)
    return res, seconds


def test_walk_to_climbs_one_ramp_all_the_way_up_as_before():
    # (a platform 300 up, its ramp in view, off to the side of the straight way)
    world = navsim.World(blocks=[(1200, -800, 2400, 800, 300)], ramps=[(600, 300, 1200, 600, "x", 0, 300)])
    res, _ = climb_to(world, Vec(1800, 0, 300 + Z))
    assert res is not None and res.ok, res
    assert world.feet == 300
    assert world.travelled < 2600, round(world.travelled)


def test_walk_to_climbs_two_flights_by_their_landing():
    # Stairs that turn back on themselves up to a platform 400 up: a flight up 200 to a landing, away from the
    # platform, and the next back up beside it to the top. From the ground the view tells only the first (the second
    # starts on the landing). The goal on the platform, straight ahead of the start.
    world = navsim.World(start=(200, 0), blocks=[(1500, -3000, 3000, 3000, 400),  # the platform
                                                 (400, 600, 700, 1200, 200),  # the landing
                                                 (1300, 900, 1500, 1200, 400)],  # the top, beside the platform
                         ramps=[(700, 600, 1300, 900, "x", 200, 0), (700, 900, 1300, 1200, "x", 200, 400)])
    res, seconds = climb_to(world, Vec(2200, 0, 400 + Z))
    assert res is not None and res.ok, res
    assert world.feet == 400
    # (to the first flight's foot ~1300, up both and across the landing ~1500, on to the goal ~1300)
    assert world.travelled < 5000, round(world.travelled)
    assert seconds < 15, seconds


def test_walk_to_takes_the_next_flight_wherever_its_top_lies():
    # Stairs up the front of a platform 400 up, turning aside at a landing 200 up: from the landing the second
    # flight's top is farther from the goal than the landing is, the way on all the same.
    world = navsim.World(start=(200, 0), blocks=[(1500, -1500, 3000, 1500, 400),  # the platform
                                                 (1200, 0, 1500, 400, 200),  # the landing
                                                 (1200, 1000, 1500, 1300, 400)],  # the top, beside the platform
                         ramps=[(1200, -600, 1500, 0, "y", 0, 200), (1200, 400, 1500, 1000, "y", 200, 400)])
    res, seconds = climb_to(world, Vec(2200, 0, 400 + Z))
    assert res is not None and res.ok, res
    assert world.feet == 400
    assert world.travelled < 5000, round(world.travelled)


def test_walk_to_a_goal_on_a_table_on_a_platform():
    # A pickup lying on a table (100 high) on a platform 300 up: the line down from it meets the table's top, so the
    # ramp up to the platform ends 100 short of that; up it all the same, then to the table.
    world = navsim.World(trace=True,
                         blocks=[(1200, -800, 2400, 800, 300), (1730, -70, 1870, 70, 400)],
                         ramps=[(600, 300, 1200, 600, "x", 0, 300)])
    res, _ = climb_to(world, Vec(1800, 0, 430), within=150)
    assert res is not None and res.ok, res
    assert world.feet == 300
    assert world.travelled < 2800, round(world.travelled)


def test_walk_to_leaves_a_ramp_that_goes_on_above_the_goals_floor():
    # A long ramp up to a deck 600 up passes a platform 300 up beside it (level with it about halfway): the goal on
    # the platform. Off the ramp where it is level with the platform, not up to the deck and down off its side.
    world = navsim.World(trace=True, blocks=[(700, 150, 1500, 750, 300), (1600, -150, 2200, 150, 600)],
                         ramps=[(400, -150, 1600, 150, "x", 0, 600)])
    res, _ = climb_to(world, Vec(1100, 450, 300 + Z))
    assert res is not None and res.ok, res
    assert world.feet == 300
    assert world.highest < 300 + 100, world.highest


def test_goal_floor_by_a_line_down():
    from autopilot.kit.control import _goal_floor

    world = navsim.World(trace=True, blocks=[(0, 0, 100, 100, 250)])
    game = world.game()
    assert _goal_floor(game, Vec(50, 50, 400), 400) == 250  # (the top under it)
    assert _goal_floor(game, Vec(500, 50, 150), 150) == 0  # (the ground)
    assert _goal_floor(game, Vec(500, 50, 900), 900) == 860  # (nothing within reach under it: over a drop)
    assert _goal_floor(game, Vec(50, 50, 200), 200) == 160  # (inside a block: the hit doesn't count)
    assert _goal_floor(navsim.World().game(), Vec(50, 50, 400), 400) == 360  # (no trace in the plugin)
