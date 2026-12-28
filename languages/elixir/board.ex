defmodule Board do
  @moduledoc """
  Where players leave the codes of their rooms for each other, as friends would by text message.
  """

  def start, do: Agent.start_link(fn -> [] end, name: Board)

  @doc "Tell others a code, once for each empty chair."
  def post(code), do: Agent.update(Board, &(&1 ++ List.duplicate(code, 5)))

  @doc "A code someone left, or nil."
  def take do
    Agent.get_and_update(Board, fn
      [] -> {nil, []}
      [code | rest] -> {code, rest}
    end)
  end
end
