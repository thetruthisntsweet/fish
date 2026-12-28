-- | Checks: the vector files, then whole random games. Usage:
--     ./check               all checks
--     ./check script WAY SEED STYLE   the actions of one random game, as text
module Main (main) where

import Control.Monad (forM, forM_, unless, when)
import Data.Char (isDigit, isSpace)
import Data.List (nub, sort)
import qualified Data.Map.Strict as M
import System.Environment (getArgs)
import System.Exit (exitFailure)

import Draws
import Fish
import Text

-- ------------------------------------------------------------ a small JSON reader
data J = O [(String, J)] | A [J] | S String | N Integer | X deriving Show

json :: String -> J
json t = fst (val (sk t))
  where
    sk = dropWhile isSpace
    val ('{' : r) = obj (sk r) []
    val ('[' : r) = arr (sk r) []
    val ('"' : r) = let (a, b) = break (== '"') r in (S a, sk (drop 1 b))
    val r@(c : _) | isDigit c = let (a, b) = span isDigit r in (N (read a), sk b)
    val r = (X, sk (dropWhile (`notElem` ",]}") r))
    obj ('}' : r) acc = (O (reverse acc), sk r)
    obj (',' : r) acc = obj (sk r) acc
    obj r acc = case val r of
      (S k, r') -> let (v, r'') = val (sk (drop 1 r')) in obj r'' ((k, v) : acc)
      _ -> error "json"
    arr (']' : r) acc = (A (reverse acc), sk r)
    arr (',' : r) acc = arr (sk r) acc
    arr r acc = let (v, r') = val r in arr r' (v : acc)

(!) :: J -> String -> J
O kv ! k = maybe (error ("no key " ++ k)) id (lookup k kv)
_ ! k = error ("not an object at " ++ k)

arr' :: J -> [J]
arr' (A xs) = xs
arr' _ = error "not an array"

int :: J -> Integer
int (N n) = n
int (S s) = read s
int _ = error "not a number"

str :: J -> String
str (S s) = s
str _ = error "not a string"

ints :: J -> [Integer]
ints = map int . arr'

w64 :: Num a => J -> a
w64 = fromInteger . int

vectors :: IO ()
vectors = do
    r <- load "rng_v1"
    let nx = r ! "next_u64"; be = r ! "below"; sh = r ! "shuffled_range_54"
    ok "splitmix" [take 5 (splitMix 1234567) == [6457827717110365317, 3203168211198807973
                    , 9817491932198370423, 4593380528125082431, 16408922859458223821]]
    ok "next_u64" [ x == y | c <- arr' (nx ! "cases")
                  , (x, y) <- zipL (ints (c ! "outputs"))
                        (map toInteger (stream (w64 (c ! "seed")) (str (nx ! "stream")) (w64 (nx ! "index"))))]
    ok "first outputs" [ take 1 (stream (w64 (c ! "seed")) (str (c ! "name")) (w64 (c ! "index")))
                         == [w64 (c ! "first")] | c <- arr' (r ! "stream_first_output")]
    ok "below" [ x == y | c <- arr' (be ! "cases")
               , (x, y) <- zipL (ints (c ! "outputs"))
                     (many (int (c ! "n")) (stream (w64 (be ! "seed")) (str (be ! "stream")) (w64 (be ! "index"))))]
    ok "shuffles" [ ints (c ! "order") == shuffle [0 .. 53] (stream (w64 (c ! "seed")) (str (sh ! "stream")) (w64 (sh ! "index")))
                  | c <- arr' (sh ! "cases")]
    d <- load "deal_v1"
    ok "deals" (concat [ [ map (map toInteger . hand p) seats == map ints (arr' (c ! "hands"))
                         , (toInteger <$> turn p) == Just (int (c ! "first_player")) ]
                       | c <- arr' (d ! "deals"), w <- [Environment, Website], let p = newGame w (w64 (c ! "seed"))])
    q <- load "priority_v1"
    ok "priority orders" [ map toInteger (priority (w64 (c ! "seed")) (w64 (c ! "window"))) == ints (c ! "order")
                         | c <- arr' (q ! "orders")]
    t <- load "tiebreak_v1"
    ok "tie-breaks" [ toInteger (seedChooses (w64 (c ! "seed")) (w64 (c ! "call_event")) (map fromInteger (ints (c ! "among"))))
                      == int (c ! "chosen") | c <- arr' (t ! "choices")]
  where
    load f = json <$> readFile ("vectors/" ++ f ++ ".json")
    zipL a b = zip a b
    many n s = let (x, s') = below n s in x : many n s'
    ok name bs = do
      putStrLn (name ++ ": " ++ show (length bs) ++ " checked, " ++ show (length (filter not bs)) ++ " wrong")
      when (null bs || not (and bs)) exitFailure

-- ------------------------------------------------------------ random players
-- Styles: 0 any move at random; 1 asks well, calls when the team has the set, and assigns rightly
-- half of the time; 2 never calls and asks at random (long games); 3 asks well, never calls
-- unless it must (run-out); 4 like 1 with clocks running out often; 5 one team takes everything.
pick :: Int -> Position -> Draws -> (Action, Draws)
pick style p d0
    | style == 0 = from (moves p)
    | Assigning c <- stage p
    , truth <- [holder p M.! x | x <- cardsOf (called c)]
    , all ((== teamOf (caller c)) . teamOf) truth, u < (if style == 4 then 4 else 7) = (Assign (caller c) truth, d1)
    | Window ans <- stage p, way p == Environment = case [s | s <- seats, s `M.notMember` ans] of
        s : _ | style `elem` [1, 4], k : _ <- owned s, u < 5 -> (Declare s k, d1)
              | style `elem` [1, 4], u == 9 -> from [m | m@(Declare s' _) <- moves p, s' == s]
              | otherwise -> (Pass s, d1)
        [] -> from (moves p)
    | style == 4, u < 4, clocks@(_ : _) <- [m | m <- moves p, m `elem` [TimeRanOut, CloseWindow]] = from clocks
    | Turn <- stage p, Just a <- turn p =
        let asksNow  = [m | m@Ask {} <- moves p]
            good     = [m | m@(Ask _ o c) <- asksNow, M.lookup c (holder p) == Just o]
            bad      = [m | m <- asksNow, m `notElem` good]
            others   = [m | m <- moves p, m `notElem` asksNow]
            mine     = [m | m <- others, callsOwn m]
        in if style `elem` [1, 4] && not (null mine) && u < 4 then from mine
           else if style `elem` [1, 4] && u == 9 && v < 2 then from others
           else if style == 5 && teamOf a == 1 && not (null bad) then from bad
           else if style `elem` [1, 3, 4, 5] && not (null good) && (u < 7 || style == 5) then from good
           else if null asksNow then from others else from asksNow
    | otherwise = from (moves p)
  where
    (u, d1) = below 10 d0
    (v, d2) = below 10 d1
    from ms = let (i, d3) = below (toInteger (length ms)) d2 in (ms !! fromInteger i, d3)
    owned s = [k | k <- [0 .. 8], k `M.notMember` scoredBy p, all ((== teamOf s) . teamOf . (holder p M.!)) (cardsOf k)]
    callsOwn m = case m of Call s k -> k `elem` owned s; Declare s k -> k `elem` owned s; _ -> False

data Tally = Tally { nAct, nTried, nAcc :: !Int, notes :: M.Map String Int }

game :: Way -> Int -> Integer -> Either String ([(Action, Position)], Tally)
game w style n = go (0 :: Int) p0 (stream (fromInteger n) "check" (fromIntegral style)) [] (Tally 0 0 0 M.empty)
  where
    p0 = newGame w (fromInteger n)
    go i p d acc t
      | Over r <- stage p = if null (moves p) then Right (reverse acc, note (show' r) t) else Left "moves after the end"
      | i > 60000 = Left "endless"
      | bad : _ <- broken p = Left ("invariant: " ++ bad ++ show p)
      | full, listed /= accepted = Left ("moves differ from what is accepted: " ++ show p)
      | not (all accepts (moves p)) = Left ("a listed move is refused: " ++ show p)
      | nub (moves p) /= moves p && full = Left "a move listed twice"
      | any (\m -> readAction (writeAction m) /= Just m) (if full then moves p else [a]) = Left "text"
      | otherwise = case play p a of
          Left e -> Left e
          Right p' | bad : _ <- steps p a p' -> Left ("step: " ++ bad ++ " " ++ show a ++ show p ++ show p')
                   | otherwise -> go (i + 1) p' d' ((a, p') : acc)
                       (seen p a p' t { nAct = nAct t + 1, nTried = nTried t + (if full then length (universe p) else 0)
                                      , nAcc = nAcc t + (if full then length accepted else 0) })
      where (a, d') = pick style p d
            full = i `mod` 97 == 0 || (case stage p of { RunOut _ -> True; Voting {} -> i `mod` 5 == 0; Choosing _ _ -> True; _ -> False })
            accepts m = either (const False) (const True) (play p m)
            accepted = sort (filter accepts (universe p))
            listed = sort (moves p)
    show' r = case r of Finished x -> "won by team " ++ show x; Unfinished -> "unfinished"

note :: String -> Tally -> Tally
note s t = t { notes = M.insertWith (+) s 1 (notes t) }

seen :: Position -> Action -> Position -> Tally -> Tally
seen p a p' = foldr (.) id ([note s | (True, s) <- table])
  where
    table =
      [ (isRun (stage p') && not (isRun (stage p)) && notRunCall, "run-out begun")
      , (isRun (stage p') && isAsk a, "run-out begun by an ask")
      , (isRun (stage p') && maybe False (\s -> null (hand p' s)) (turn p'), "run-out caller without cards")
      , (isCall && a == TimeRanOut, "assignment timed out")
      , (isChoice && a == TimeRanOut, "choice timed out")
      , (isVote && a == TimeRanOut, "vote timed out")
      , (isVote && isVoteEnd && tie, "tied vote")
      , (isChoice && maybe False (null . hand p) (turn' p), "choice by a caller without cards")
      , (one, "choice with one candidate")
      , (calls p && Turn == stage p, "call on a turn")
      , (discarded, "declaration discarded")
      , (Turn == stage p && null [() | Ask {} <- moves p], "turn with no legal ask") ]
    isRun s = case s of RunOut _ -> True; _ -> False
    notRunCall = case stage p of Assigning c -> source c /= FromRunOut; _ -> True
    isAsk Ask {} = True
    isAsk _ = False
    isCall = case stage p of Assigning _ -> True; _ -> False
    isChoice = case stage p of Choosing _ _ -> True; _ -> False
    isVote = case stage p of Voting {} -> True; _ -> False
    isVoteEnd = events p' == events p + 1
    turn' q = case stage q of Choosing s _ -> Just s; _ -> Nothing
    tie = case (stage p, a) of
      (Voting _ vs _, Vote s to) -> length (nub (to : M.elems (M.delete s vs))) == 3
      _ -> False
    one = case stage p of { Voting t vs _ -> M.null vs && length (candidates p t) == 1
                          ; Choosing s _ -> length (candidates p (teamOf s)) == 1; _ -> False }
    calls q = case (a, stage q) of (Call _ _, Turn) -> True; _ -> False
    discarded = case (stage p, stage p') of
      (Window ans, Assigning _) -> length [() | Just _ <- M.elems ans] + (case a of Declare _ _ -> 1; _ -> 0) > (1 :: Int)
      _ -> False

-- | What must hold in every position of an unfinished game.
broken :: Position -> [String]
broken p = [s | (False, s) <-
    [ (M.size (holder p) + 6 * M.size (scoredBy p) == 54, "54 cards (R.9)")
    , (sum (map (length . hand p) seats) == M.size (holder p), "every card in one hand")
    , (all (\k -> all (`M.member` holder p) (cardsOf k) /= (k `M.member` scoredBy p)) [0 .. 8], "sets whole")
    , (score p 0 < 5 && score p 1 < 5, "nobody has five yet (R.7.1)")
    , (asks p < 1000, "fewer than 1000 asks (R.8.2)")
    , (maybe False (\s -> not (null (hand p s)) || runOut || settling) (turn p), "the turn is with cards (R.9)")
    , (not (null (moves p)), "somebody can move (R.9)")
    , (runOut == (length live == 1) || settling || inRunOutAssign, "run-out exactly when a team is empty (R.6.2)")
    , (case stage p of { Voting t _ _ -> not (null (candidates p t)); Choosing s _ -> not (null (candidates p (teamOf s))); _ -> True }, "candidates (R.5.1)")
    ]]
  where
    live = [t | t <- [0, 1 :: Int], any (not . null . hand p) (members t)]
    runOut = case stage p of { RunOut _ -> True; Assigning c -> source c == FromRunOut; _ -> False }
    inRunOutAssign = runOut
    settling = case stage p of { Choosing _ _ -> True; Voting {} -> True; _ -> False }

-- | What must hold of every step.
steps :: Position -> Action -> Position -> [String]
steps p a p' = [s | (False, s) <-
    [ (events p' - events p == (if ended then 1 else 0), "event count (D.8)")
    , (asks p' - asks p == (if asked then 1 else 0), "ask count")
    , (windows p' - windows p == expected, "window count (R.4.2, R.6.2, R.8.3)")
    , (M.size (scoredBy p') - M.size (scoredBy p) == (if settled then 1 else 0), "one set per call")
    , (not asked || moved <= 1, "an ask moves one card at most")
    , (asked || settled || holder p == holder p', "cards move only by asks and calls")
    , (way p' == way p && seed p' == seed p, "way and seed stay")
    , (way p == Environment || not opened || events p == events p', "website windows open on presses only")
    ]]
  where
    asked = case a of Ask {} -> True; _ -> False
    settled = case stage p of Assigning _ -> True; _ -> False
    ended = asked || settled || (case stage p' of { Voting {} -> False; _ -> case stage p of { Voting {} -> True; Choosing _ _ -> True; _ -> False } })
    moved = length [() | c <- [0 .. 53], M.lookup c (holder p) /= M.lookup c (holder p')]
    opened = case (stage p, stage p') of (Window _, Window _) -> False; (_, Window _) -> True; _ -> False
    selected = case stage p' of RunOut _ -> True; _ -> False
    expected = if opened || selected then 1 else 0

-- | A wide sample of actions, well-formed or not, that takes in all that could be legal.
universe :: Position -> [Action]
universe p =
    [CloseWindow, TimeRanOut] ++ map Pass wide
    ++ [Ask a o c | a <- wide, o <- wide, c <- [-1 .. 54]]
    ++ concat [[Declare s k, Call s k] | s <- wide, k <- [-1 .. 9]]
    ++ concat [[Choose s k, Vote s k] | s <- wide, k <- wide]
    ++ [Assign s hs | s <- wide, hs <- few]
    ++ [Assign s hs | Assigning _ <- [stage p], s <- seats, hs <- sequence (replicate 6 (members (teamOf s)))]
  where
    wide = [-1 .. 6]
    few = [[0, 0, 0, 0, 0, 3], [3, 3, 3, 3, 3, 0], [0, 1, 2], [], [3, 4, 5, 3, 4, 5, 3], [0, 1, 2, 0, 1, 6], [-1, 0, 0, 0, 0, 0]]

main :: IO ()
main = getArgs >>= \args -> case args of
  ["script", w, n, style] -> case game (if w == "website" then Website else Environment) (read style) (read n) of
      Left e -> putStrLn e >> exitFailure
      Right (g, _) -> putStrLn (w ++ " " ++ n) >> forM_ g (putStrLn . writeAction . fst)
  _ -> do
    vectors
    forM_ [Environment, Website] $ \w -> forM_ [0 .. 5] $ \style -> do
      let many = if style `elem` [2, 3] then 20 else 150
      rs <- forM [1 .. many] $ \n -> case game w style (n + 1000 * toInteger style) of
        Left e -> putStrLn ("FAILED " ++ show (w, style, n) ++ " " ++ e) >> exitFailure
        Right (_, t) -> return t
      unless (null rs) $ putStrLn (show w ++ ", style " ++ show style ++ ": " ++ show many ++ " games, "
        ++ show (sum (map nAct rs)) ++ " actions, " ++ show (sum (map nTried rs)) ++ " actions tried, "
        ++ show (sum (map nAcc rs)) ++ " accepted; " ++ show (M.toList (M.unionsWith (+) (map notes rs))))
