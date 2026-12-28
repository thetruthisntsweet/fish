defmodule Person do
  @moduledoc """
  Someone who has Fish open, and a bad connection. A person opens a tab (a `Player` process) and
  then, every few seconds, does one of the things that happen to real people:

  - the tab is killed, with no goodbye, and opened again a moment later, just before 30 seconds are
    up, just after, or much later;
  - the tab falls silent: its connection stays open, but it reads and says nothing;
  - Fish is opened in a second tab, sometimes while the first is silent;
  - the tab reads slowly for a while;
  - it sends nonsense, or something it has sent before;
  - it leaves the queue, or a room, at once after joining, or while a table is forming.

  What to do and when is drawn from the seed. After closing time a person only plays on.
  """
  import Notes, only: [note: 3]

  # How long to stay away, in milliseconds, and how often. The seat goes to a bot after 30 seconds.
  @away [
    {30, 50, 1_000},
    {25, 1_000, 20_000},
    {15, 28_000, 29_300},
    {15, 30_700, 33_000},
    {15, 40_000, 60_000}
  ]

  @doc "As `Player.run`, with `often`: the longest time between two troubles, in milliseconds."
  def run(who, cookie, seed, rules) do
    :rand.seed(:exsss, {seed, who, 1})
    me = %{who: who, cookie: cookie, seed: seed, rules: rules, tabs: 0, tab: nil}
    me |> open() |> live()
  end

  defp open(me) do
    n = me.tabs + 1
    {pid, _} = spawn_monitor(fn -> Player.run(me.who, me.cookie, me.seed, me.rules, n) end)
    %{me | tabs: n, tab: {n, pid}}
  end

  defp live(me) do
    {_, pid} = me.tab

    receive do
      # The tab went home, or the server closed it. A tab that is not the latest does not matter.
      {:DOWN, _, :process, ^pid, :went_home} ->
        if closing?(me), do: :ok, else: me |> open() |> live()

      {:DOWN, _, :process, ^pid, _} ->
        return(me)

      {:DOWN, _, :process, _, _} ->
        live(me)
    after
      :rand.uniform(me.rules.often) -> if closing?(me), do: play_on(me), else: trouble(me)
    end
  end

  # Closing time: no more trouble, but whatever game is on is played out.
  defp play_on(me) do
    {_, pid} = me.tab
    left = me.rules.closing + me.rules.grace - now()

    receive do
      {:DOWN, _, :process, ^pid, :went_home} -> :ok
      {:DOWN, _, :process, ^pid, _} -> me |> open() |> play_on()
      {:DOWN, _, :process, _, _} -> play_on(me)
    after
      max(left, 0) -> vanish(me)
    end
  end

  defp trouble(me) do
    {_, pid} = me.tab

    case :rand.uniform(100) do
      n when n <= 35 ->
        vanish(me)
        return(me)

      n when n <= 45 ->
        send(pid, {:silent, between(1_000, 80_000)})
        live(me)

      n when n <= 55 ->
        # As when a phone changes network: the old connection hangs, and a new one is opened.
        send(pid, {:silent, between(20_000, 45_000)})
        Process.sleep(between(0, 3_000))
        me |> open() |> live()

      n when n <= 65 ->
        me |> open() |> live()

      n when n <= 75 ->
        send(pid, {:slow, between(50, 400), between(10, 60)})
        live(me)

      n when n <= 90 ->
        send(
          pid,
          {:nonsense, Enum.random(~w(broken unknown extra again far old hello half long)a)}
        )

        live(me)

      _ ->
        send(pid, :dither)
        live(me)
    end
  end

  defp vanish(me) do
    {n, pid} = me.tab
    Process.exit(pid, :kill)

    receive do
      {:DOWN, _, :process, ^pid, _} -> note(me.who, "killed", %{tab: n})
    end
  end

  defp return(me) do
    Process.sleep(away())
    if closing?(me), do: me |> open() |> play_on(), else: me |> open() |> live()
  end

  defp away, do: away(:rand.uniform(100), @away)
  defp away(n, [{odds, least, most} | _]) when n <= odds, do: between(least, most)
  defp away(n, [{odds, _, _} | rest]), do: away(n - odds, rest)

  defp between(least, most), do: least + :rand.uniform(most - least + 1) - 1
  defp now, do: System.monotonic_time(:millisecond)
  defp closing?(me), do: now() > me.rules.closing
end
