-- | Random numbers, as determinism.md sections 1-4 describe them ("fish-rng-v1").
module Draws (Draws, splitMix, stream, below, choice, shuffle, sha256) where

import Data.Bits
import Data.Char (ord)
import Data.Foldable (toList)
import qualified Data.Sequence as Seq
import Data.Word

-- | An endless supply of 64-bit numbers.
type Draws = [Word64]

-- | Section 1. SplitMix64 from a starting state.
splitMix :: Word64 -> Draws
splitMix s = mix s' : splitMix s'
  where
    s' = s + 0x9E3779B97F4A7C15
    mix z0 = z2 `xor` (z2 `shiftR` 31)
      where z1 = (z0 `xor` (z0 `shiftR` 30)) * 0xBF58476D1CE4E5B9
            z2 = (z1 `xor` (z1 `shiftR` 27)) * 0x94D049BB133111EB

-- | Section 2. The stream for a game seed, a name and an index.
stream :: Word64 -> String -> Word64 -> Draws
stream seed name index = splitMix (fromBytes (take 8 (sha256 message)))
  where
    message = ascii "fish-rng-v1" ++ [0] ++ toBytes 8 seed
           ++ [fromIntegral (length name)] ++ ascii name ++ toBytes 8 index
    ascii = map (fromIntegral . ord)

-- | Section 3. A whole number in [0, n), for 1 <= n <= 2^64, and the draws left over.
below :: Integer -> Draws -> (Integer, Draws)
below n draws = case dropWhile (< threshold) (map toInteger draws) of
    x : _ -> (x `mod` n, drop 1 (dropWhile ((< threshold) . toInteger) draws))
    []    -> error "below: the draws ran out"
  where threshold = (2 ^ (64 :: Int) - n) `mod` n

-- | Section 3. One item of a list that is not empty.
choice :: [a] -> Draws -> a
choice items draws = items !! fromInteger (fst (below (toInteger (length items)) draws))

-- | Section 4. Fisher-Yates, from the last place down to the second.
shuffle :: [a] -> Draws -> [a]
shuffle items = go (length items - 1) (Seq.fromList items)
  where
    go i xs draws
      | i < 1     = toList xs
      | otherwise = go (i - 1) (swap i (fromInteger j) xs) rest
      where (j, rest) = below (toInteger i + 1) draws
    swap i j xs = Seq.update i (Seq.index xs j) (Seq.update j (Seq.index xs i) xs)

-- Bytes, most significant first.
toBytes :: (Integral a, Bits a) => Int -> a -> [Word8]
toBytes n x = [fromIntegral (x `shiftR` (8 * i)) | i <- [n - 1, n - 2 .. 0]]

fromBytes :: (Num a, Bits a) => [Word8] -> a
fromBytes = foldl' (\a b -> a `shiftL` 8 .|. fromIntegral b) 0

-- | SHA-256 (FIPS 180-4).
sha256 :: [Word8] -> [Word8]
sha256 message = concatMap (toBytes 4) (foldl' block start (chunks 64 padded))
  where
    len    = length message
    padded = message ++ [0x80] ++ replicate ((55 - len) `mod` 64) 0
          ++ toBytes 8 (8 * fromIntegral len :: Word64)
    start  = [fraction 2 p | p <- take 8 primes]

chunks :: Int -> [a] -> [[a]]
chunks _ [] = []
chunks n xs = a : chunks n b where (a, b) = splitAt n xs

block :: [Word32] -> [Word8] -> [Word32]
block h bytes = zipWith (+) h (foldl' step h (zip roundConstants schedule))
  where
    schedule = take 64 (extend (map fromBytes (chunks 4 bytes)))
    extend w = case w of
        x : _ -> x : extend (drop 1 w ++ [x + s0 (w !! 1) + w !! 9 + s1 (w !! 14)])
        []    -> []
    s0 x = rotateR x 7 `xor` rotateR x 18 `xor` shiftR x 3
    s1 x = rotateR x 17 `xor` rotateR x 19 `xor` shiftR x 10
    step [a, b, c, d, e, f, g, i] (k, w) = [t1 + t2, a, b, c, d + t1, e, f, g]
      where
        t1 = i + (rotateR e 6 `xor` rotateR e 11 `xor` rotateR e 25)
               + ((e .&. f) `xor` (complement e .&. g)) + k + w
        t2 = (rotateR a 2 `xor` rotateR a 13 `xor` rotateR a 22)
               + ((a .&. b) `xor` (a .&. c) `xor` (b .&. c))
    step _ _ = error "sha256: a state has eight words"

-- The standard's constants are the first 32 bits after the point of the square roots (start)
-- and cube roots (rounds) of the first primes.
roundConstants :: [Word32]
roundConstants = [fraction 3 p | p <- take 64 primes]

fraction :: Int -> Integer -> Word32
fraction r p = fromInteger (search 0 (2 ^ (40 :: Int)))
  where
    target = p * 2 ^ (32 * r)
    search lo hi                      -- lo^r <= target < hi^r
      | hi - lo == 1      = lo
      | mid ^ r <= target = search mid hi
      | otherwise         = search lo mid
      where mid = (lo + hi) `div` 2 :: Integer

primes :: [Integer]
primes = [n | n <- [2 ..], all (\d -> n `mod` d /= 0) [2 .. n - 1]]
