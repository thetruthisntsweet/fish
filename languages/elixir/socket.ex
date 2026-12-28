defmodule Socket do
  @moduledoc """
  A WebSocket to a server on this machine, by hand (RFC 6455). It only ever connects to 127.0.0.1:
  there is no way to give it another address.

  The process that opens it owns it. If that process is killed the connection is simply gone, with
  no goodbye, as when a laptop is shut.
  """

  defstruct [:tcp, buffer: "", parts: ""]

  @here {127, 0, 0, 1}
  @magic "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

  @doc "Open `/ws` with a session cookie. `{:ok, socket}` or `{:error, why}`."
  def open(port, cookie) do
    with {:ok, tcp} <-
           :gen_tcp.connect(@here, port, [:binary, active: false, nodelay: true], 5000),
         key = Base.encode64(:crypto.strong_rand_bytes(16)),
         :ok <-
           :gen_tcp.send(tcp, [
             "GET /ws HTTP/1.1\r\nHost: 127.0.0.1:#{port}\r\nUpgrade: websocket\r\n",
             "Connection: Upgrade\r\nSec-WebSocket-Key: #{key}\r\nSec-WebSocket-Version: 13\r\n",
             "Cookie: fish_session=#{cookie}\r\n\r\n"
           ]),
         {:ok, head, rest} <- head(tcp, "") do
      proof = Base.encode64(:crypto.hash(:sha, key <> @magic))

      if head =~ ~r"^HTTP/1.1 101 " and head =~ proof,
        do: {:ok, %Socket{tcp: tcp, buffer: rest}},
        else: {:error, {:refused, head |> String.split("\r\n") |> hd()}}
    end
  end

  defp head(tcp, got) do
    case String.split(got, "\r\n\r\n", parts: 2) do
      [head, rest] ->
        {:ok, head, rest}

      [_] ->
        with {:ok, more} <- :gen_tcp.recv(tcp, 0, 10_000), do: head(tcp, got <> more)
    end
  end

  @doc "Ask for the next bytes: they come to this process as `{:tcp, port, bytes}`."
  def listen(socket) do
    :inet.setopts(socket.tcp, active: :once)
    socket
  end

  @doc """
  What some bytes complete: `{messages, socket}`, each message `{:text, text}` or `{:closed, code}`.
  The connection's own pings are answered here. (The game's pings are messages like any other.)
  """
  def read(socket, bytes), do: frames(%{socket | buffer: socket.buffer <> bytes}, [])

  defp frames(%{buffer: buffer} = socket, done) do
    case frame(buffer) do
      nil -> {Enum.reverse(done), socket}
      {last, kind, body, rest} -> took(%{socket | buffer: rest}, last, kind, body, done)
    end
  end

  defp frame(<<last::1, 0::3, kind::4, 0::1, 126::7, n::16, body::binary-size(n), rest::binary>>),
    do: {last, kind, body, rest}

  defp frame(<<last::1, 0::3, kind::4, 0::1, 127::7, n::64, body::binary-size(n), rest::binary>>),
    do: {last, kind, body, rest}

  defp frame(<<last::1, 0::3, kind::4, 0::1, n::7, body::binary-size(n), rest::binary>>)
       when n < 126,
       do: {last, kind, body, rest}

  defp frame(_), do: nil

  # 0: more of a message, 1: text, 8: close, 9: ping.
  defp took(socket, 1, kind, body, done) when kind in [0, 1],
    do: frames(%{socket | parts: ""}, [{:text, socket.parts <> body} | done])

  defp took(socket, 0, kind, body, done) when kind in [0, 1],
    do: frames(%{socket | parts: socket.parts <> body}, done)

  defp took(socket, 1, 8, <<code::16, _::binary>>, done),
    do: frames(socket, [{:closed, code} | done])

  defp took(socket, 1, 8, _, done), do: frames(socket, [{:closed, nil} | done])

  defp took(socket, 1, 9, body, done) do
    put(socket, 10, body)
    frames(socket, done)
  end

  defp took(socket, 1, 10, _, done), do: frames(socket, done)

  @doc "Send a message, as JSON."
  def say(socket, message), do: put(socket, 1, JSON.encode!(message))

  @doc "Send any text at all."
  def text(socket, text), do: put(socket, 1, text)

  @doc "Close politely."
  def close(socket) do
    put(socket, 8, <<1000::16>>)
    :gen_tcp.close(socket.tcp)
  end

  defp put(socket, kind, body), do: :gen_tcp.send(socket.tcp, seal(kind, body))

  @doc "A frame as a client has to send it: whole, and masked."
  def seal(kind, body) do
    mask = :crypto.strong_rand_bytes(4)

    size =
      case byte_size(body) do
        n when n < 126 -> <<1::1, n::7>>
        n when n < 65_536 -> <<1::1, 126::7, n::16>>
        n -> <<1::1, 127::7, n::64>>
      end

    long = :binary.copy(mask, div(byte_size(body), 4) + 1)
    masked = :crypto.exor(body, binary_part(long, 0, byte_size(body)))
    [<<1::1, 0::3, kind::4>>, size, mask, masked]
  end
end
