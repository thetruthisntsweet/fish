-- | Actions and positions as plain text; FORMAT.md describes it.
module Text (readStart, readAction, writeAction, writePosition) where

import qualified Data.Map.Strict as M
import Data.Char (isDigit)
import Data.Word (Word64)

import Fish

readStart :: String -> Maybe (Way, Word64)
readStart line = case words line of
    ["environment", s] -> (,) Environment <$> readSeed s
    ["website", s]     -> (,) Website <$> readSeed s
    _                  -> Nothing
  where
    readSeed s | not (null s), all isDigit s, n < 2 ^ (64 :: Int) = Just (fromInteger n)
               | otherwise = Nothing
      where n = read s :: Integer

readAction :: String -> Maybe Action
readAction line = case words line of
    []       -> Nothing
    w : args -> traverse number args >>= build w
  where
    number s | not (null s), length s <= 4, all isDigit s = Just (read s)
             | otherwise = Nothing
    build w ns = case (w, ns) of
      ("ask", [a, o, c])  -> Just (Ask a o c)
      ("declare", [s, k]) -> Just (Declare s k)
      ("pass", [s])       -> Just (Pass s)
      ("call", [s, k])    -> Just (Call s k)
      ("assign", s : hs)  -> Just (Assign s hs)
      ("choose", [s, to]) -> Just (Choose s to)
      ("vote", [s, to])   -> Just (Vote s to)
      ("close", [])       -> Just CloseWindow
      ("timeout", [])     -> Just TimeRanOut
      _                   -> Nothing

writeAction :: Action -> String
writeAction action = case action of
    Ask a o c   -> line "ask" [a, o, c]
    Declare s k -> line "declare" [s, k]
    Pass s      -> line "pass" [s]
    Call s k    -> line "call" [s, k]
    Assign s hs -> line "assign" (s : hs)
    Choose s to -> line "choose" [s, to]
    Vote s to   -> line "vote" [s, to]
    CloseWindow -> "close"
    TimeRanOut  -> "timeout"
  where line w ns = unwords (w : map show ns)

writePosition :: Position -> [String]
writePosition p =
    [ "way " ++ (case way p of Environment -> "environment"; Website -> "website")
    , "seed " ++ show (seed p) ]
    ++ [ unwords ("hand" : show s : map show (hand p s)) | s <- seats ]
    ++ [ unwords ["score", show (score p 0), show (score p 1)] ]
    ++ [ unwords ("sets" : show t : [show k | (k, u) <- M.toAscList (scoredBy p), u == t])
       | t <- [0, 1] ]
    ++ [ "turn " ++ maybe "-" show (turn p)
       , "stage " ++ writeStage
       , "windows " ++ show (windows p)
       , "events " ++ show (events p)
       , "asks " ++ show (asks p)
       , "result " ++ (case stage p of
                         Over (Finished t) -> "finished " ++ show t
                         Over Unfinished   -> "unfinished"
                         _                 -> "-") ]
  where
    writeStage = case stage p of
      Window answers   -> unwords ("window" : map (answer answers) seats)
      Turn             -> "turn"
      Assigning c      -> unwords ["assign", show (caller c), show (called c), origin (source c)]
      Choosing s e     -> unwords ["choose", show s, list (candidates p (teamOf s)), show e]
      Voting t votes e -> unwords (["vote", show t, list (candidates p t), show e]
                                   ++ [maybe "-" show (M.lookup s votes) | s <- members t])
      RunOut s         -> "runout " ++ show s
      Over _           -> "over"
    answer answers s = case M.lookup s answers of
      Nothing       -> "-"
      Just Nothing  -> "pass"
      Just (Just k) -> show k
    origin src = case src of FromWindow -> "window"; FromTurn -> "turn"; FromRunOut -> "runout"
    list = foldr1 (\a b -> a ++ "," ++ b) . map show
