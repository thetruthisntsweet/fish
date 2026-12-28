defmodule Notes do
  @moduledoc """
  What every player did and was shown, one JSON object a line, with the time in milliseconds. One
  process writes the file, so a player that is killed loses nothing it had already noted.
  """

  def start(path) do
    # The process that writes has to be the one that opens.
    pid = spawn_link(fn -> path |> File.open!([:write, :raw, :delayed_write]) |> write() end)
    Process.register(pid, Notes)
  end

  defp write(file) do
    receive do
      {:note, line} ->
        :ok = :file.write(file, [line, ?\n])
        write(file)

      {:stop, from} ->
        :ok = File.close(file)
        send(from, :written)
    end
  end

  def note(who, what, more \\ %{}) do
    at = System.os_time(:millisecond)
    here = %{at: at, who: who, what: what}
    # Which of the player's tabs this is, counting from 1.
    here = if tab = Process.get(:tab), do: Map.put(here, :tab, tab), else: here
    send(Notes, {:note, JSON.encode!(Map.merge(more, here))})
  end

  def stop do
    send(Notes, {:stop, self()})

    receive do
      :written -> :ok
    after
      60_000 -> raise "the notes were not written"
    end
  end

  @doc """
  A short name for something the server sent, the same whatever order its keys came in: a hash of
  it as JSON with sorted keys and no spaces. Python can work out the same name.
  """
  def name(data) do
    :crypto.hash(:sha256, plain(data)) |> binary_part(0, 12) |> Base.encode16(case: :lower)
  end

  defp plain(map) when is_map(map) do
    inside = for key <- Enum.sort(Map.keys(map)), do: [JSON.encode!(key), ?:, plain(map[key])]
    [?{, Enum.intersperse(inside, ?,), ?}]
  end

  defp plain(list) when is_list(list),
    do: [?[, list |> Enum.map(&plain/1) |> Enum.intersperse(?,), ?]]

  defp plain(one), do: JSON.encode!(one)
end
