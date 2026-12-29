// Reads positions and has the proved programs answer them (LG8). It decides nothing itself.
//
// A line is "masks;sizes;facts;deal": for each card the seats it may have been dealt to, as a mask;
// the cards each seat was dealt; each fact as "seat:card card card", with "|" between facts; and one
// deal that fits, as each card's seat. The fast program answers. Without a deal the slow one does.
// The answer is a mask for each card, or "does not fit".

using System;
using System.Collections.Generic;
using System.Linq;
using System.Numerics;
using Seats = Dafny.Set<System.Numerics.BigInteger>;

static class Run {
  static int[] Numbers(string text, char between) =>
    text.Split(new[] {between}, StringSplitOptions.RemoveEmptyEntries).Select(int.Parse).ToArray();

  static Seats Named(IEnumerable<int> numbers) =>
    Seats.FromCollection(numbers.Select(n => new BigInteger(n)));

  static Seats FromMask(int mask) =>
    Named(Enumerable.Range(0, 30).Where(s => (mask >> s & 1) == 1));

  static _module.Position Read(string[] parts) {
    var may = Numbers(parts[0], ',').Select(FromMask).ToArray();
    var size = Numbers(parts[1], ',').Select(n => new BigInteger(n)).ToArray();
    var needs = parts[2].Split(new[] {'|'}, StringSplitOptions.RemoveEmptyEntries).Select(fact => {
      var sides = fact.Split(':');
      return new _module.Need(new BigInteger(int.Parse(sides[0])), Named(Numbers(sides[1], ' ')));
    }).ToArray();
    return new _module.Position(Dafny.Sequence<Seats>.FromElements(may),
      Dafny.Sequence<BigInteger>.FromElements(size),
      Dafny.Sequence<_module.Need>.FromElements(needs));
  }

  static void Main() {
    string line;
    while ((line = Console.ReadLine()) != null) {
      var parts = line.Split(';');
      Dafny.Sequence<Seats> named;
      var fits = true;
      if (parts[3] == "") {
        _module.__default.Slow(Read(parts), out named);
      } else {
        var deal = Numbers(parts[3], ',').Select(n => new BigInteger(n)).ToArray();
        _module.__default.Fast(Read(parts), Dafny.Sequence<BigInteger>.FromElements(deal),
          out fits, out named);
      }
      if (!fits) { Console.WriteLine("does not fit"); continue; }
      Console.WriteLine(string.Join(",", named.Elements.Select(seats =>
        seats.Elements.Sum(s => 1 << (int)s))));
    }
  }
}
