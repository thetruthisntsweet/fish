defmodule Player do
  @moduledoc """
  One made-up player: Fish open in one browser tab. It is written from docs/server.md §5.

  It joins the queue, answers every ping, and plays at random: when the server offers actions it
  waits a moment and takes one, and now and then it presses Call. It never thinks. After a game it
  answers the question about notes and joins the queue again. In a crowd with bad connections
  (`Person`) it is also told to fall silent, read slowly, send nonsense or dither.
  """
  import Notes, only: [note: 2, note: 3]

  # The page says "protocol 3".
  @protocol 3
  # How often a player presses Call when it does not have to.
  @press_odds 0.04

  defstruct [:who, :socket, :rules, :last, slow: {0, 0}, playing: false, moves: 0, games: 0]

  @doc """
  Play until told to stop. `rules`: `port`; `hurry`, the longest wait before a move, in
  milliseconds; `patience`, how long to wait in the queue before going home; `closing`, the time
  after which nobody joins the queue again; `rooms`, how often to play in a room instead.
  """
  def run(who, cookie, seed, rules, tab \\ 1) do
    :rand.seed(:exsss, {seed, who, 1 + tab})
    Process.put(:tab, tab)

    case Socket.open(rules.port, cookie) do
      {:ok, socket} ->
        note(who, "opened")
        Socket.say(socket, %{type: "client_hello", protocol_version: @protocol})
        me = %Player{who: who, socket: socket, rules: rules}
        # What came with the handshake's answer is not lost.
        {messages, socket} = Socket.read(socket, "")
        handle(messages, wait(%{me | socket: socket}))

      {:error, why} ->
        note(who, "not opened", %{why: inspect(why)})
    end
  end

  defp loop(me) do
    Socket.listen(me.socket)

    receive do
      {:tcp, _, bytes} ->
        me = dawdle(me)
        {messages, socket} = Socket.read(me.socket, bytes)
        handle(messages, %{me | socket: socket})

      {:tcp_closed, _} ->
        note(me.who, "cut off")

      {:tcp_error, _, why} ->
        note(me.who, "cut off", %{why: inspect(why)})

      {:move, n, message} ->
        if n == me.moves, do: Socket.say(me.socket, message)
        loop(%{me | last: message})

      {:silent, ms} ->
        note(me.who, "silent", %{ms: ms})
        Process.sleep(ms)
        note(me.who, "listening")
        loop(me)

      {:slow, ms, times} ->
        note(me.who, "slow", %{ms: ms * times})
        loop(%{me | slow: {ms, times}})

      {:nonsense, kind} ->
        note(me.who, "nonsense", %{kind: kind})
        nonsense(kind, me)

      :dither ->
        # Leave and come back at once, wherever the server is with it.
        note(me.who, "dithered")

        for type <- ~w(leave join_queue leave join_queue),
            do: Socket.say(me.socket, %{type: type})

        loop(me)

      {:bored, games} ->
        if me.playing or games != me.games do
          loop(me)
        else
          note(me.who, "went home")
          Socket.say(me.socket, %{type: "leave"})
          Socket.close(me.socket)
          exit(:went_home)
        end
    end
  end

  defp dawdle(%{slow: {_, 0}} = me), do: me

  defp dawdle(%{slow: {ms, times}} = me) do
    Process.sleep(ms)
    %{me | slow: {ms, times - 1}}
  end

  defp nonsense(:half, me) do
    # Half a frame, and then nothing.
    whole = IO.iodata_to_binary(Socket.seal(1, ~s({"type": "leave"})))
    :gen_tcp.send(me.socket.tcp, binary_part(whole, 0, 9))
    note(me.who, "cut off")
    exit(:half)
  end

  defp nonsense(kind, me) do
    case kind do
      :broken -> Socket.text(me.socket, "{")
      :unknown -> Socket.say(me.socket, %{type: "win"})
      :extra -> Socket.say(me.socket, %{type: "act", index: 0, sure: true})
      :again -> for _ <- 1..3, do: Socket.say(me.socket, me.last || %{type: "pong", nonce: 1})
      :far -> Socket.say(me.socket, %{type: "press", set_id: 0, seen: 1_000_000})
      :old -> Socket.say(me.socket, %{type: "press", set_id: 0, seen: nil})
      :hello -> Socket.say(me.socket, %{type: "client_hello", protocol_version: @protocol})
      :long -> Socket.text(me.socket, String.duplicate("fish", 50_000))
    end

    loop(me)
  end

  defp handle([], me), do: loop(me)
  defp handle([{:closed, code} | _], me), do: note(me.who, "closed", %{code: code})

  defp handle([{:text, text} | rest], me) do
    message = JSON.decode!(text)
    handle(rest, heard(message["type"], message, me))
  end

  # ---------------------------------------------------------------- what the server can say

  defp heard("server_hello", _, me) do
    note(me.who, "hello")
    me
  end

  defp heard("ping", %{"nonce" => nonce}, me) do
    Socket.say(me.socket, %{type: "pong", nonce: nonce})
    me
  end

  defp heard("lobby", message, me) do
    note(me.who, "lobby", %{waiting: message["waiting"], people: message["people"]})

    cond do
      message["waiting"] != nil ->
        # The first in a room tells the others its code.
        if message["waiting"] == "group" and message["people"] == 1,
          do: Board.post(message["code"])

        me

      System.monotonic_time(:millisecond) > me.rules.closing ->
        send(self(), {:bored, me.games})
        %{me | playing: false}

      true ->
        join(me)
        wait(%{me | playing: false})
    end
  end

  defp heard("update", message, me) do
    view = message["view"]
    last = view["last_event"]
    # An older move belongs to an older update, and is dropped.
    me = %{me | playing: true, moves: me.moves + 1}

    note(me.who, "shown", %{
      view: Notes.name(view),
      seat: view["seat"],
      phase: view["phase"],
      event: last && last["number"],
      bots: message["bots"]
    })

    case choose(message, view) do
      nil ->
        :ok

      move ->
        Process.send_after(self(), {:move, me.moves, move}, :rand.uniform(me.rules.hurry + 1) - 1)
    end

    me
  end

  defp heard("rejected", message, me) do
    note(me.who, "rejected", Map.drop(message, ["type"]))
    me
  end

  defp heard("note_question", message, me) do
    note(me.who, "asked", Map.drop(message, ["type"]))
    Socket.say(me.socket, %{type: "note_answer", answer: Enum.random(["yes", "no", "declined"])})
    wait(%{me | playing: false, games: me.games + 1})
  end

  defp heard("error", message, me) do
    note(me.who, "told", Map.drop(message, ["type"]))
    # A room that has filled or gone: the queue will do.
    if message["message"] =~ "room", do: Socket.say(me.socket, %{type: "join_queue"})
    me
  end

  defp heard(kind, _, me) do
    note(me.who, "did not understand", %{kind: kind})
    me
  end

  # Most join the queue; some play in rooms.
  defp join(me) do
    Socket.say(me.socket, %{type: "join_queue"} |> room(:rand.uniform() < me.rules.rooms))
  end

  defp room(queue, false), do: queue

  defp room(_, true) do
    case Board.take() do
      nil -> %{type: "create_room"}
      code -> %{type: "join_room", code: code}
    end
  end

  defp wait(me) do
    Process.send_after(self(), {:bored, me.games}, me.rules.patience)
    me
  end

  # ---------------------------------------------------------------- what to do

  defp choose(message, view) do
    actions = message["actions"]
    sets = message["pressable"]
    on_turn = view["phase"] == "turn" and view["current"] == view["seat"]

    cond do
      # On a turn with no ask left there is nothing to do but call.
      sets != [] and ((on_turn and actions == []) or :rand.uniform() < @press_odds) ->
        seen = view["last_event"] && view["last_event"]["number"]
        %{type: "press", set_id: Enum.random(sets), seen: seen}

      actions != [] ->
        %{type: "act", index: Enum.random(actions)}

      true ->
        nil
    end
  end
end
