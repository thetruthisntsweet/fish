# What a small game is worth, in exact fractions (LG6; docs/miniature.md §3).
#
#     julia languages/julia/exact.jl GAME [GAME ...]
#
# A file holds a game between two teams and a lottery over plans for each. For each team this finds
# the most it can earn against the other's lottery. Team 0 cannot earn more than `high`, and team 1
# cannot hold it below `low`, so the value lies between. If the two are the same fraction, that is
# the value, whoever found the lotteries and however. There is no decimal number anywhere.
#
# Everything in a file is a whole number, and a fraction is two of them. scripts/exact_teams.py
# writes the files. The names follow docs/miniature.md: a *type* is a hand a player might hold, and
# a *set* of types is written as the bits of a whole number.

# ---------------------------------------------------------------- reading

struct Numbers
    bytes::Vector{UInt8}
    at::Base.RefValue{Int}
end
Numbers(path::String) = Numbers(read(path), Ref(1))

skip!(n::Numbers) =
    while n.at[] <= length(n.bytes) && n.bytes[n.at[]] <= 0x20
        n.at[] += 1
    end

function word!(n::Numbers)
    skip!(n)
    from = n.at[]
    while n.at[] <= length(n.bytes) && n.bytes[n.at[]] > 0x20
        n.at[] += 1
    end
    from < n.at[] || error("the file ends early")
    from:n.at[]-1
end

function whole!(n::Numbers)::Int
    out, minus = 0, false
    for (k, i) in enumerate(word!(n))
        d = Int(n.bytes[i]) - Int('0')
        if k == 1 && n.bytes[i] == UInt8('-')
            minus = true
        elseif 0 <= d <= 9
            out = Base.checked_add(Base.checked_mul(out, 10), d)
        else
            error("not a whole number")
        end
    end
    minus ? -out : out
end

"A fraction, of any size."
function fraction!(n::Numbers)
    a, b = (parse(BigInt, String(n.bytes[word!(n)])) for _ in 1:2)
    a // b
end
wholes!(n::Numbers, k::Int) = [whole!(n) for _ in 1:k]

# ---------------------------------------------------------------- the game

"Where an action can lead. Seat s's type t is type `types[s][t]` of seat `seat[s]` there, or 0."
struct Link
    child::Int
    chance::Rational{BigInt}
    seat::Vector{Int}
    types::Vector{Vector{Int}}
end

"`legal`: the types that may do it. `ranked`: a blind player has to choose it without looking."
struct Action
    legal::Int
    ranked::Bool
    links::Vector{Link}
end

"""
`pays`: for each deal that gets here, everyone's types and what it is worth to team 0. With an
`owner`, one of that team's seats, each as likely, names its teammates' types; `pays` is then the
deal's chance alone, and `right` and `wrong` are what the owner earns. `same`: relabellings that
change nothing here.
"""
struct End
    pays::Vector{Tuple{Vector{Int},Rational{BigInt}}}
    owner::Int
    right::Rational{BigInt}
    wrong::Rational{BigInt}
    same::Vector{Tuple{Vector{Int},Vector{Vector{Int}}}}
end

struct Node
    types::Vector{Int}
    acted::Vector{Bool}
    mover::Int  # 0 for chance
    actions::Vector{Action}
    over::Union{End,Nothing}
end

struct Game
    teams::NTuple{2,Vector{Int}}
    blind::NTuple{2,Bool}
    nodes::Vector{Node}
end

function relabel!(n, types)
    seat, to = Int[], Vector{Int}[]
    for k in types
        push!(seat, whole!(n) + 1)
        push!(to, wholes!(n, k) .+ 1)  # -1, which cannot get there, becomes 0
    end
    seat, to
end

function game!(n::Numbers)
    teams = ntuple(_ -> wholes!(n, whole!(n)) .+ 1, 2)
    all(1 <= length(t) <= 3 for t in teams) || error("teams of one to three")
    blind = (whole!(n) == 1, whole!(n) == 1)
    seats = sum(length, teams)
    nodes = map(1:whole!(n)) do i
        types = wholes!(n, seats)
        all(>(0), types) || error("a player with no types")
        acted = wholes!(n, seats) .== 1
        mover = whole!(n) + 1
        over = nothing
        if whole!(n) == 1
            owner, right, wrong = whole!(n) + 1, fraction!(n), fraction!(n)
            pays = [(wholes!(n, seats) .+ 1, fraction!(n)) for _ in 1:whole!(n)]
            over = End(pays, owner, right, wrong, [relabel!(n, types) for _ in 1:whole!(n)])
        end
        actions = map(1:whole!(n)) do _
            legal, ranked = whole!(n), whole!(n) == 1
            links = map(1:whole!(n)) do _
                child, chance = whole!(n) + 1, fraction!(n)
                child > i || error("a child comes before its parent")
                Link(child, chance, relabel!(n, types)...)
            end
            Action(legal, ranked, links)
        end
        Node(types, acted, mover, actions, over)
    end
    Game(teams, blind, nodes)
end

# ---------------------------------------------------------------- a team's own view

"""
A team's cells: one for each end and each way for its players to have types there. `count`: how many
histories a node stands for. `group`: cells that relabelling makes the same, by their first.
"""
struct View
    game::Game
    side::Int
    seats::Vector{Int}
    first::Vector{Int}
    cells::Int
    count::Vector{Int}
    group::Vector{Int}
    members::Vector{Int}
end

shape(v::View, i) = ntuple(p -> p <= length(v.seats) ? v.game.nodes[i].types[v.seats[p]] : 1, 3)

"The place of these types, one for each of the team's players, among all of them at node i."
function place(v::View, i, own)
    a, b, _ = shape(v, i)
    x = length(own)
    v.first[i] + own[1] + (x > 1 ? a * (own[2] - 1) : 0) + (x > 2 ? a * b * (own[3] - 1) : 0)
end

function View(game::Game, side::Int)
    seats, n = game.teams[side], length(game.nodes)
    first, cells = zeros(Int, n), 0
    count = zeros(Int, n)
    count[1] = 1
    for (i, node) in enumerate(game.nodes)
        if node.over !== nothing
            first[i] = cells
            cells += prod(node.types[s] for s in seats)
        end
        for a in node.actions, link in a.links
            count[link.child] = Base.checked_add(count[link.child], count[i])
        end
    end
    v = View(game, side, seats, first, cells, count, collect(1:cells), zeros(Int, cells))
    root(x) = (while v.group[x] != x; x = v.group[x]; end; x)
    for (i, node) in enumerate(game.nodes)
        node.over === nothing && continue
        for (seat, to) in node.over.same, own in Iterators.product((1:node.types[s] for s in seats)...)
            there = [0 for _ in seats]
            for (p, s) in enumerate(seats)
                there[findfirst(==(seat[s]), seats)] = to[s][own[p]]
            end
            a, b = root(place(v, i, own)), root(place(v, i, there))
            v.group[max(a, b)] = min(a, b)
        end
    end
    for x in 1:cells
        v.group[x] = root(x)
        v.members[v.group[x]] += 1
    end
    v
end

"The set a set of types becomes beyond a link."
function moved(to::Vector{Int}, set::Int)
    out = 0
    for (t, there) in enumerate(to)
        set >> (t - 1) & 1 == 1 && there > 0 && (out |= 1 << (there - 1))
    end
    out
end

holds(set, t) = set >> (t - 1) & 1 == 1

# ---------------------------------------------------------------- playing the plans given

"""
Read a team's lottery and work out how often it reaches each of its cells. A plan is what it does at
each history for the sets of types it has kept: which types take each action or, in a last guess,
which types each player names. Anything the rules do not allow is refused.
"""
function lottery!(n::Numbers, v::View)
    game, seats = v.game, v.seats
    reach = Dict{Int,Rational{BigInt}}()
    total = big(0) // 1
    for _ in 1:whole!(n)
        weight = fraction!(n)
        weight > 0 || error("a weight must be more than 0")
        total += weight
        does = Dict{Tuple{Int,Vector{Int}},Vector{Int}}()
        for _ in 1:whole!(n)
            i, state = whole!(n) + 1, wholes!(n, length(seats))
            does[i, state] = wholes!(n, whole!(n))
        end
        for (cell, x) in played(v, does)
            reach[cell] = get(reach, cell, big(0) // 1) + weight * x
        end
    end
    total == 1 || error("the weights add up to $total and not 1")
    # The lottery is averaged over the histories a node stands for, and over relabellings.
    grouped = Dict{Int,Rational{BigInt}}()
    for (cell, x) in reach
        g = v.group[cell]
        grouped[g] = get(grouped, g, big(0) // 1) + x // v.members[g]
    end
    grouped
end

function played(v::View, does)
    game, seats = v.game, v.seats
    out = Dict{Int,Rational{BigInt}}()
    here = [Dict{Vector{Int},Int}() for _ in game.nodes]
    here[1][[(1 << game.nodes[1].types[s]) - 1 for s in seats]] = 1
    for (i, node) in enumerate(game.nodes), (state, times) in here[i]
        if node.over !== nothing
            for own in Iterators.product((filter(t -> holds(state[p], t), 1:node.types[s])
                                          for (p, s) in enumerate(seats))...)
                earned = node.over.owner == v.side ? guessed(v, node, state, own, does[i, state]) : 1
                cell = place(v, i, own)
                out[cell] = get(out, cell, big(0) // 1) + times * earned // v.count[i]
            end
            continue
        end
        p = findfirst(==(node.mover), seats)
        parts = p === nothing ? Int[] : does[i, state]
        p === nothing || allowed(node, parts, state[p], game.blind[v.side])
        for (j, action) in enumerate(node.actions)
            now = copy(state)
            p === nothing || (now[p] = parts[j])
            any(==(0), now) && continue
            for link in action.links
                there = zeros(Int, length(seats))
                for (q, s) in enumerate(seats)
                    there[findfirst(==(link.seat[s]), seats)] = moved(link.types[s], now[q])
                end
                any(==(0), there) && continue
                here[link.child][there] = Base.checked_add(get(here[link.child], there, 0), times)
            end
        end
    end
    out
end

"Whether the mover's types may share the actions like this."
function allowed(node, parts, set, blind)
    length(parts) == length(node.actions) || error("a plan for another game")
    seen = 0
    for (part, action) in zip(parts, node.actions)
        part & seen == 0 || error("a type does two things")
        part & ~action.legal == 0 || error("a type does what it may not")
        seen |= part
    end
    seen == set || error("a type does nothing")
    blind || return
    # In some one order of the ranked actions, every type takes the first it may.
    left = [j for (j, a) in enumerate(node.actions) if a.ranked]
    waiting = reduce(|, parts[left]; init=0)
    while waiting != 0
        k = findfirst(j -> parts[j] != 0 && waiting & node.actions[j].legal & ~parts[j] == 0, left)
        k === nothing && error("a blind player looked at its hand")
        waiting &= ~parts[left[k]]
        deleteat!(left, k)
    end
end

"""
What a last guess earns when the players' types are `own`. `names`: for each player and each of its
types, the type it names for everyone, itself included. It can depend on nothing else.
"""
function guessed(v, node, state, own, names)
    k, at, right = length(own), 0, 0
    length(names) == k * sum(node.types[s] for s in v.seats) || error("a guess for another game")
    for p in 1:k
        named = @view names[at + (own[p] - 1) * k + 1:at + own[p] * k]
        named[p] + 1 == own[p] || error("a player names another type for itself")
        right += all(named[q] + 1 == own[q] for q in 1:k)
        at += node.types[v.seats[p]] * k
    end
    (right * node.over.right + (k - right) * node.over.wrong) // k
end

# ---------------------------------------------------------------- the best reply

"What each of a team's cells is worth against the other team's lottery."
function worth(v::View, other::View, reach)
    out = Dict{Int,Rational{BigInt}}()
    for (i, node) in enumerate(v.game.nodes)
        node.over === nothing && continue
        for (types, p) in node.over.pays
            x = get(reach, other.group[place(other, i, types[other.seats])], big(0) // 1)
            iszero(x) && continue
            to0 = node.over.owner == 2 ? -p : p
            cell = place(v, i, types[v.seats])
            out[cell] = get(out, cell, big(0) // 1) + (v.side == 1 ? to0 : -to0) * x
        end
    end
    out
end

"""
The most the team can earn. Fractions are slow, so all are put over one denominator and the tables
hold whole numbers. No table can hold more than `limit`, which is worked out first: it decides which
kind of whole number is safe, so none can overflow.
"""
function best(v::View, faced)
    certain = all(isone(l.chance) for n in v.game.nodes for a in n.actions for l in a.links)
    if !certain
        own = [get(faced, c, big(0) // 1) for c in 1:v.cells]
        return tabulate(v, own, 1, Rational{BigInt}), Rational{BigInt}
    end
    # A last guess divides by the number of players, and by what its own two prizes are over.
    over = [n.over for n in v.game.nodes if n.over !== nothing && n.over.owner == v.side]
    extra = length(v.seats) * reduce(lcm, (lcm(e.right.den, e.wrong.den) for e in over); init=big(1))
    scale = extra * reduce(lcm, (x.den for x in values(faced)); init=big(1))
    own = zeros(BigInt, v.cells)
    for (c, x) in faced
        own[c] = numerator(x * scale)
    end
    top = limit(v, own)
    for T in (Int64, Int128, BigInt)
        if T === BigInt || top < typemax(T) ÷ 4
            return big(tabulate(v, T.(own), extra, T)) // scale, T
        end
    end
end

"No total, of a table or on the way to one, can be further from 0 than this."
function limit(v::View, own)
    nodes = v.game.nodes
    most = zeros(BigInt, length(nodes))
    for i in length(nodes):-1:1
        node = nodes[i]
        if node.over !== nothing
            here = sum(abs, @view own[v.first[i]+1:v.first[i]+prod(shape(v, i))])
            e = node.over
            most[i] = e.owner == v.side ? 3 * here * max(1, ceil(BigInt, abs(e.right) + abs(e.wrong))) : here
        else
            most[i] = sum((most[l.child] for a in node.actions for l in a.links); init=big(0))
        end
    end
    maximum(most)
end

const Table{T} = Array{T,3}

"From a number for each type to the total for each set of them, for the players marked `every`, and
to the total for all of them for the rest. Set s is row s + 1."
function by_set(own::Table{T}, every) where {T}
    for p in 1:3
        k = size(own, p)
        if !every[p]
            own = sum(own; dims=p)
            continue
        end
        out = zeros(T, ntuple(q -> q == p ? 1 << k : size(own, q), 3))
        for set in 1:(1<<k)-1
            low = trailing_zeros(set) + 1
            selectdim(out, p, set + 1) .= selectdim(out, p, (set & (set - 1)) + 1) .+ selectdim(own, p, low)
        end
        own = out
    end
    own
end

function tabulate(v::View, own::Vector{T}, extra, ::Type{T}) where {T}
    nodes = v.game.nodes
    tables = Vector{Table{T}}(undef, length(nodes))
    acted(i) = ntuple(p -> p <= length(v.seats) && nodes[i].acted[v.seats[p]], 3)
    at(i) = reshape(@view(own[v.first[i]+1:v.first[i]+prod(shape(v, i))]), shape(v, i))
    for i in length(nodes):-1:1
        node = nodes[i]
        if node.over !== nothing
            tables[i] = if node.over.owner == v.side
                last_guess(Array(at(i)), node.over, length(v.seats), acted(i), extra)
            else
                by_set(Array(at(i)), acted(i))
            end
            continue
        end
        mover = findfirst(==(node.mover), v.seats)
        wide = ntuple(p -> acted(i)[p] || p === mover, 3)
        dims = ntuple(p -> wide[p] ? 1 << shape(v, i)[p] : 1, 3)
        if mover === nothing
            total = zeros(T, dims)
            for a in node.actions, link in a.links
                follow!(total, v, node, link, tables[link.child], wide)
            end
            tables[i] = total
            continue
        end
        gains = map(node.actions) do a
            gain = zeros(T, dims)
            for link in a.links
                follow!(gain, v, node, link, tables[link.child], wide)
            end
            order = (filter(!=(mover), 1:3)..., mover)
            reshape(permutedims(gain, order), :, dims[mover])
        end
        final = [all(l -> nodes[l.child].over !== nothing && nodes[l.child].over.owner != v.side, a.links)
                 for a in node.actions]
        shared = share(gains, node.actions, final, v.game.blind[v.side], T)
        others = filter(!=(mover), 1:3)
        back = reshape(shared, dims[others[1]], dims[others[2]], dims[mover])
        whole = permutedims(back, invperm((others..., mover)))
        tables[i] = acted(i)[mover] ? whole : selectdim(whole, mover, dims[mover]:dims[mover]) |> Array
    end
    tables[1][end]
end

"Add what lies beyond a link, for every set of types here."
function follow!(total::Table{T}, v, node, link, beyond, wide) where {T}
    step = (1, size(beyond, 1), size(beyond, 1) * size(beyond, 2))
    rows = ntuple(3) do p
        p > length(v.seats) && return [0]
        s = v.seats[p]
        q = findfirst(==(link.seat[s]), v.seats)
        k = node.types[s]
        sets = wide[p] ? (0:(1<<k)-1) : ((1<<k)-1:(1<<k)-1)
        # A side of length 1 is a player who has not moved: its only row is for all its types.
        [size(beyond, q) == 1 ? 0 : moved(link.types[s], set) * step[q] for set in sets]
    end
    certain = isone(link.chance)
    chance = certain ? one(T) : T(link.chance)
    a, b, c = rows
    @inbounds for z in eachindex(c), y in eachindex(b)
        base = 1 + b[y] + c[z]
        @simd for x in eachindex(a)
            total[x, y, z] += chance * beyond[base+a[x]]
        end
    end
end

"""
The best total for each set of the mover's types, when every type takes one action. `gains[j][r, s]`:
what action j is worth to set s, whatever r stands for. `final`: actions after which the team has
nothing left to decide. Such an action is worth to a set what it is worth to each type in it, so
each type can take the best of them by itself, and together they are one action.
"""
function share(gains::Vector{Matrix{T}}, actions, final, blind, ::Type{T}) where {T}
    rest, sets = size(gains[1])
    best = zeros(T, rest, sets)
    seen = 0
    function add!(gain, legal)
        for set in sets-1:-1:1  # the smaller sets are still without this action
            set & ~(seen | legal) == 0 || continue
            must, may = set & ~seen, set & seen & legal  # nothing before will do for `must`
            fresh, part = must != 0, may
            while true
                taken = must | part
                taken == 0 && break
                left = set & ~taken
                @inbounds @simd for r in 1:rest
                    x = best[r, left+1] + gain[r, taken+1]
                    best[r, set+1] = fresh ? x : max(best[r, set+1], x)
                end
                fresh = false
                part == 0 && break
                part = (part - 1) & may
            end
        end
        seen |= legal
    end
    ranked = [j for (j, a) in enumerate(actions) if blind && a.ranked]
    alone = setdiff(findall(final), ranked)
    for (j, a) in enumerate(actions)
        j in ranked || j in alone || add!(gains[j], a.legal)
    end
    if !isempty(alone)
        gain = zeros(T, rest, sets)
        legal = reduce(|, (actions[j].legal for j in alone))
        for t in 0:trailing_zeros(sets)-1
            legal >> t & 1 == 1 || continue
            most = reduce((x, y) -> max.(x, y),
                          (gains[j][:, (1<<t)+1] for j in alone if actions[j].legal >> t & 1 == 1))
            for s in 1:sets-1
                s >> t & 1 == 1 && (gain[:, s+1] .+= most)
            end
        end
        add!(gain, legal)
    end
    if !isempty(ranked)
        all_ranked = reduce(|, (actions[j].legal for j in ranked))
        known = Dict(0 => zeros(T, rest, sets))
        # One order for every type: the best for those in `room`, who have not been served yet.
        function serve(room)
            get!(known, room) do
                out = nothing
                for j in ranked
                    room & actions[j].legal == 0 && continue
                    later = serve(room & ~actions[j].legal)
                    these = [gains[j][r, (s&room&actions[j].legal)+1] + later[r, s+1]
                             for r in 1:rest, s in 0:sets-1]
                    out = out === nothing ? these : max.(out, these)
                end
                out
            end
        end
        add!(serve(all_ranked), all_ranked)
    end
    seen == sets - 1 || error("a type has nothing it may do")
    best
end

"""
The last guess, for every set of types kept. The guesser, each player as likely, knows its own type
and names the types of the others that are worth most.
"""
function last_guess(own::Table{T}, e::End, players, acted, extra) where {T}
    dims = ntuple(p -> acted[p] ? 1 << size(own, p) : 1, 3)
    out = zeros(T, dims)
    extra == 1 || (own = own .÷ T(extra))  # exact, and made up for in the two prizes
    right, wrong = T(e.right * extra // players), T(e.wrong * extra // players)
    for at in CartesianIndices(out)
        sets = ntuple(p -> acted[p] ? at[p] - 1 : (1 << size(own, p)) - 1, 3)
        total = zero(T)
        for p in 1:players, t in 1:size(own, p)
            holds(sets[p], t) || continue
            most = every = zero(T)
            for x in CartesianIndices(own)
                x[p] == t && all(holds(sets[q], x[q]) for q in 1:3) || continue
                every += own[x]
                most = max(most, own[x])
            end
            total += right * most + wrong * (every - most)
        end
        out[at] = total
    end
    out
end

# ---------------------------------------------------------------- the two bounds

"The bounds the lotteries in a file prove, and the kinds of number used."
function bounds(path::String)
    n = Numbers(path)
    game = game!(n)
    views = (View(game, 1), View(game, 2))
    reaches = map(v -> lottery!(n, v), views)
    skip!(n)
    n.at[] > length(n.bytes) || error("the file goes on too long")
    high, a = best(views[1], worth(views[1], views[2], reaches[2]))
    low, b = best(views[2], worth(views[2], views[1], reaches[1]))
    -low, high, (a, b)
end

if abspath(PROGRAM_FILE) == @__FILE__
    isempty(ARGS) && error("usage: julia exact.jl GAME [GAME ...]")
    for path in ARGS
        seconds = @elapsed (low, high, kinds) = bounds(path)
        word = low == high ? "exact" : "apart"
        println(join((path, low, high, word, round(seconds; digits=1), kinds...), '\t'))
    end
end
