# A crowd of made-up players for a Fish server on this machine (LG14).
#
#   elixir crowd.exs calm|bad PORT COOKIES NOTES SEED HURRY PATIENCE SECONDS OFTEN GRACE
#
# COOKIES: a file with a session on each line, one for each player. NOTES: where to write what they
# did and were shown. HURRY: the longest wait before a move, in milliseconds. PATIENCE: how long a
# player waits for a table before it goes home. SECONDS: after this long nobody starts another game.
# OFTEN: in a bad crowd, the longest time between two troubles, in milliseconds. GRACE: seconds after
# closing time when everyone still playing leaves for good. scripts/crowd.py runs this and checks the notes.

for file <- ~w(socket notes board player person), do: Code.require_file("#{file}.ex", __DIR__)

[mood, port, cookies, notes, seed, hurry, patience, seconds, often, grace] = System.argv()

rules = %{
  port: String.to_integer(port),
  hurry: String.to_integer(hurry),
  patience: String.to_integer(patience),
  closing: System.monotonic_time(:millisecond) + 1000 * String.to_integer(seconds),
  often: String.to_integer(often),
  grace: 1000 * String.to_integer(grace),
  rooms: 0.15
}

Notes.start(notes)
Board.start()
live = if mood == "bad", do: &Person.run/4, else: &Player.run/4

players =
  for {cookie, who} <- cookies |> File.read!() |> String.split() |> Enum.with_index() do
    spawn_monitor(fn -> live.(who, cookie, String.to_integer(seed), rules) end)
  end

for {pid, ref} <- players do
  receive do
    {:DOWN, ^ref, :process, ^pid, why} when why in [:normal, :went_home] -> :ok
    {:DOWN, ^ref, :process, ^pid, why} -> Notes.note(-1, "a player broke", %{why: inspect(why)})
  end
end

Notes.stop()
