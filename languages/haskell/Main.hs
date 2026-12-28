-- | Plays a game from standard input; FORMAT.md describes what is read and written.
module Main (main) where

import qualified Data.Map.Strict as M
import System.Exit (exitFailure)
import System.IO

import Fish
import Text

main :: IO ()
main = do
    hSetBuffering stdout (BlockBuffering Nothing)
    input <- filter meaningful . lines <$> getContents
    case input of
      first : rest | Just (w, s) <- readStart first -> do
          let p = newGame w s
          reply (writePosition p)
          loop p rest
      _ -> reply ["refused the first line must be: environment SEED, or: website SEED"]
             >> exitFailure
  where meaningful l = case words l of { [] -> False; (c : _) -> take 1 c /= "#" }

loop :: Position -> [String] -> IO ()
loop _ [] = return ()
loop p (line : rest)
    | words line == ["moves"] = reply (map writeAction (moves p)) >> loop p rest
    | otherwise = case maybe (Left "this line cannot be read") (play p) (readAction line) of
        Left why -> reply ["refused " ++ why] >> loop p rest
        Right p' -> M.size (holder p') `seq` reply (writePosition p') >> loop p' rest

-- Every reply ends with a line "end", and is sent off at once.
reply :: [String] -> IO ()
reply ls = putStr (unlines (ls ++ ["end"])) >> hFlush stdout
