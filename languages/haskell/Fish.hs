-- | The rules of Fish, after Canonical Ruleset v1.2. "R." numbers are its rules; "D." numbers
-- are sections of determinism.md; "G." numbers are entries in guesses.md, where the text left
-- a choice open.
module Fish
  ( Seat, Team, Card, SetNo, Way (..), Source (..), Call (..), Stage (..), Result (..)
  , Position (..), Action (..), Refusal
  , newGame, play, moves
  , seats, teamOf, members, setOf, cardsOf, hand, score, candidates, priority, seedChooses
  ) where

import Control.Monad (replicateM, unless)
import Data.List (sort)
import qualified Data.Map.Strict as M
import Data.Word (Word64)

import Draws

-- ---------------------------------------------------------------- Components (R.1)

type Seat  = Int   -- 0 to 5, clockwise (R.1.1)
type Team  = Int   -- 0: seats 0, 1, 2.  1: seats 3, 4, 5 (R.1.1)
type Card  = Int   -- 0 to 53; 6 * set + position (R.1.2, D.6)
type SetNo = Int   -- 0 to 8 (R.1.3, D.6)

seats :: [Seat]
seats = [0 .. 5]

allSets :: [SetNo]
allSets = [0 .. 8]

teamOf :: Seat -> Team                                                        -- R.1.1
teamOf s = s `div` 3

members :: Team -> [Seat]
members t = [s | s <- seats, teamOf s == t]

otherTeam :: Team -> Team
otherTeam t = 1 - t

setOf :: Card -> SetNo                                                        -- R.1.3
setOf c = c `div` 6

cardsOf :: SetNo -> [Card]
cardsOf k = [6 * k .. 6 * k + 5]

-- ---------------------------------------------------------------- Positions

-- | The two ways of playing (R.8.9).
data Way = Environment | Website
  deriving (Eq, Show)

data Position = Position
  { way      :: Way
  , seed     :: Word64
  , holder   :: M.Map Card Seat     -- who holds each card still in play
  , scoredBy :: M.Map SetNo Team    -- which team scored each set no longer in play
  , turn     :: Maybe Seat          -- the current player; nobody once the game is over (G.18, G.30)
  , windows  :: Int                 -- windows opened so far, the open one included (R.8.1, G.13)
  , events   :: Int                 -- events so far, so also the next event's number (D.8)
  , asks     :: Int                 -- asks so far (R.8.2)
  , stage    :: Stage
  } deriving (Eq, Show)

data Stage
  = Window (M.Map Seat (Maybe SetNo))   -- a declaration window is open; the answers so far
  | Turn                                -- the current player is to ask or call (R.3.1)
  | Assigning Call                      -- the caller is to assign the six cards (R.4.3)
  | Choosing Seat Int                   -- the caller is to choose who takes the turn (R.5.2);
                                        --   the Int is the call's event number (D.8)
  | Voting Team (M.Map Seat Seat) Int   -- the other team votes on it: voter to nominee (R.5.2)
  | RunOut Seat                         -- the selected caller is to name a set (R.6.2)
  | Over Result
  deriving (Eq, Show)

data Call = Call_ { caller :: Seat, called :: SetNo, source :: Source }
  deriving (Eq, Show)

data Source = FromWindow | FromTurn | FromRunOut
  deriving (Eq, Show)

data Result = Finished Team | Unfinished
  deriving (Eq, Show)

data Action
  = Ask Seat Seat Card      -- asker, opponent, card (R.3.2)
  | Declare Seat SetNo      -- declare a call in a window; on the website also: press Call (R.4.3)
  | Pass Seat               -- answer a window without declaring (environment)
  | Call Seat SetNo         -- call on one's turn (environment), or in run-out
  | Assign Seat [Seat]      -- the holders of the set's six cards, in order of the cards (R.4.1)
  | Choose Seat Seat        -- the caller, and who takes the turn (R.5.2)
  | Vote Seat Seat          -- the voter, and who should take the turn (R.5.2)
  | CloseWindow             -- the window's one second is over (website, R.8.3)
  | TimeRanOut              -- the time for an assignment, a choice or a vote is over (website)
  deriving (Eq, Ord, Show)

type Refusal = String

hand :: Position -> Seat -> [Card]
hand p s = [c | (c, h) <- M.toAscList (holder p), h == s]

holdsCards :: Position -> Seat -> Bool
holdsCards p s = s `elem` holder p

score :: Position -> Team -> Int
score p t = length (filter (== t) (M.elems (scoredBy p)))

inPlay :: Position -> [SetNo]
inPlay p = [k | k <- allSets, k `M.notMember` scoredBy p]

-- | Those who may be given the turn by a team: its players holding cards (R.5.1).
candidates :: Position -> Team -> [Seat]
candidates p t = filter (holdsCards p) (members t)

-- ---------------------------------------------------------------- What the seed decides

newGame :: Way -> Word64 -> Position
newGame w s = startTurn first Position
    { way = w, seed = s, holder = M.fromList (zip deal dealtTo), scoredBy = M.empty
    , turn = Nothing, windows = 0, events = 0, asks = 0, stage = Turn }
  where
    deal    = shuffle [0 .. 53] (stream s "deal" 0)                           -- R.1.4, D.6
    dealtTo = concatMap (replicate 9) seats
    first   = fromInteger (fst (below 6 (stream s "first_player" 0)))         -- R.1.4, D.6

-- | The priority order of the window with this index (R.8.1, D.7).
priority :: Word64 -> Int -> [Seat]
priority s index = concat [[leader, other] | (leader, other) <- pairs]
  where
    d0 = stream s "priority" (fromIntegral index)
    (firstTeam, d1) = below 2 d0
    (start0, d2)    = below 3 d1
    (start1, _)     = below 3 d2
    clockwise t start = [3 * t + (fromInteger start + i) `mod` 3 | i <- [0, 1, 2]]
    pairs | firstTeam == 0 = zip (clockwise 0 start0) (clockwise 1 start1)
          | otherwise      = zip (clockwise 1 start1) (clockwise 0 start0)

-- | The seed's choice among some seats after the call with this event number (R.5.2, D.8).
seedChooses :: Word64 -> Int -> [Seat] -> Seat
seedChooses s callEvent among = choice (sort among) (stream s "tiebreak" (fromIntegral callEvent))

-- ---------------------------------------------------------------- What follows an event

-- | A player gets, or keeps, the turn. This is where everything goes after an ask or a choice.
startTurn :: Seat -> Position -> Position
startTurn s p = case way p of
    Environment -> openWindow M.empty p'       -- a window opens before the player acts: R.4.2
    Website     -> p' { stage = Turn }         -- no window until somebody presses: R.8.3
  where p' = p { turn = Just s }

openWindow :: M.Map Seat (Maybe SetNo) -> Position -> Position
openWindow answers p = p { stage = Window answers, windows = windows p + 1 }  -- R.8.1

-- | If one team holds no cards, the team that does (R.6.2).
onlyTeamWithCards :: Position -> Maybe Team
onlyTeamWithCards p = case [t | t <- [0, 1], not (null (candidates p t))] of
    [t] -> Just t
    _   -> Nothing

-- | The next run-out caller is selected, which counts as a window (R.6.2; G.14-G.16, G.18).
selectRunOutCaller :: Team -> Position -> Position
selectRunOutCaller t p = case [s | s <- priority (seed p) (windows p), teamOf s == t] of
    s : _ -> p { stage = RunOut s, turn = Just s, windows = windows p + 1 }
    []    -> error "a priority order always holds three seats of each team"

end :: Result -> Position -> Position
end r p = p { stage = Over r, turn = Nothing }

-- | A window closes: the declaration first in priority order proceeds (R.4.3, R.8.1).
closeWindow :: M.Map Seat (Maybe SetNo) -> Position -> Position
closeWindow answers p =
    case [Call_ s k FromWindow | s <- priority (seed p) (windows p - 1)
                               , Just (Just k) <- [M.lookup s answers]] of
      call : _ -> p { stage = Assigning call }
      []       -> p { stage = Turn }                                          -- R.4.2

-- | A call is settled. No assignment means that the caller's time ran out (R.4.3).
settle :: Call -> Maybe [Seat] -> Position -> Position
settle (Call_ s k _) assignment p
    | score p' scorer == 5             = end (Finished scorer) p'             -- R.7.1, R.7.2
    | Just t <- onlyTeamWithCards p'   = selectRunOutCaller t p'              -- R.6.2: no choice
    | scorer == teamOf s               = p' { stage = Choosing s callEvent }  -- R.5.2
    | otherwise                        = p' { stage = Voting scorer M.empty callEvent }
  where
    correct   = assignment == Just [holder p M.! c | c <- cardsOf k]          -- R.4.4
    scorer    = if correct then teamOf s else otherTeam (teamOf s)            -- R.4.4
    callEvent = events p
    p' = p { holder   = M.filterWithKey (\c _ -> setOf c /= k) (holder p)     -- R.4.5
           , scoredBy = M.insert k scorer (scoredBy p)
           , events   = events p + 1 }                                        -- D.8

-- | The after-call choice is made; it is an event (R.4.2, D.8).
chosen :: Seat -> Position -> Position
chosen s p = startTurn s p { events = events p + 1 }

-- | The vote ends: most votes wins, and the seed breaks a tie (R.5.2). With no votes at all
-- every candidate is level at nought, and the seed chooses among all of them, as R.5.2 says.
countVotes :: Team -> M.Map Seat Seat -> Int -> Position -> Position
countVotes t votes callEvent p = case leaders of
    [s] -> chosen s p
    _   -> chosen (seedChooses (seed p) callEvent leaders) p
  where
    votesFor s = length (filter (== s) (M.elems votes))
    most       = maximum (map votesFor (candidates p t))
    leaders    = [s | s <- candidates p t, votesFor s == most]

-- ---------------------------------------------------------------- Playing

-- | The position after an action, or why the action is refused.
play :: Position -> Action -> Either Refusal Position
play p action = case (action, stage p) of

  (_, Over _) -> refuse "the game is over (R.7)"

  -- Asking (R.3)
  (Ask a o c, Turn) -> do
    need (turn p == Just a)              "only the current player may ask (R.3.1)"
    need (o `elem` members (otherTeam (teamOf a)))
                                         "an ask names an opponent (R.3.2)"
    need (c `elem` [0 .. 53])            "there is no such card (R.1.2)"
    need (holdsCards p o)                "that opponent holds no cards (R.3.2)"
    need (setOf c `elem` map setOf (hand p a))
                                         "the asker holds no card of that set (R.3.2)"
    need (M.lookup c (holder p) /= Just a) "the asker holds that card (R.3.2)"
    let success = M.lookup c (holder p) == Just o                             -- R.2.4
        p' = p { asks = asks p + 1, events = events p + 1
               , holder = if success then M.insert c a (holder p) else holder p }  -- R.3.3
    return $ case onlyTeamWithCards p' of
      _ | asks p' == 1000 -> end Unfinished p'                                -- R.8.2
      Just t              -> selectRunOutCaller t p'                          -- R.6.2
      Nothing             -> startTurn (if success then a else o) p'          -- R.3.3

  -- Declaring (R.4.3), out of turn and without cards too (R.4.2)
  (Declare s k, Turn) | way p == Website -> do                                -- R.8.3: a press
    needSeat s
    needInPlay k
    return (openWindow (M.singleton s (Just k)) p)
  (Declare s k, Window answers) -> do
    needInPlay k
    answer s (Just k) answers
  (Pass s, Window answers) | way p == Environment -> answer s Nothing answers -- G.5
  (CloseWindow, Window answers) | way p == Website -> return (closeWindow answers p) -- R.8.3

  -- Calling without a window: on a turn in the environment (R.4.2), or in run-out (R.6.2)
  (Call s k, Turn) | way p == Environment -> do
    need (turn p == Just s)              "only the current player may call now (R.3.1, R.4.2)"
    needInPlay k
    return p { stage = Assigning (Call_ s k FromTurn) }
  (Call s k, RunOut selected) -> do
    need (s == selected)                 "only the selected caller may call (R.6.2)"
    needInPlay k
    return p { stage = Assigning (Call_ s k FromRunOut) }

  -- Assigning the six cards (R.4.1, R.4.3)
  (Assign s holders, Assigning call) -> do
    need (s == caller call)              "only the caller assigns the cards (R.4.3)"
    need (length holders == 6)           "all six cards must be assigned (R.4.6)"
    need (all (`elem` members (teamOf s)) holders)
                                         "cards are assigned to the caller's own team (R.4.6)"
    return (settle call (Just holders) p)
  (TimeRanOut, Assigning call) | way p == Website -> return (settle call Nothing p)  -- R.4.3

  -- The after-call choice (R.5)
  (Choose s to, Choosing chooser _) -> do
    need (s == chooser)                  "the caller makes this choice (R.5.2)"
    needCandidate (teamOf s) to
    return (chosen to p)
  (TimeRanOut, Choosing s callEvent) | way p == Website ->                    -- R.5.2
    return (chosen (seedChooses (seed p) callEvent (candidates p (teamOf s))) p)
  (Vote s to, Voting t votes callEvent) -> do
    need (s `elem` members t)            "only the team that scored votes (R.5.2)"
    need (s `M.notMember` votes)         "that seat has voted already (R.5.2)"
    needCandidate t to
    let votes' = M.insert s to votes
    return $ if M.size votes' == 3 then countVotes t votes' callEvent p       -- G.23
                                   else p { stage = Voting t votes' callEvent }
  (TimeRanOut, Voting t votes callEvent) | way p == Website ->                -- R.5.2
    return (countVotes t votes callEvent p)

  (_, now) -> refuse ("this cannot be done " ++ describe now)

  where
    refuse = Left
    need ok why = unless ok (refuse why)
    needSeat s        = need (s `elem` seats) "there is no such seat (R.1.1)"
    needInPlay k      = need (k `elem` inPlay p) "that set is not in play (R.4.6)"
    needCandidate t s = need (s `elem` candidates p t)
                          "the turn goes to a player holding cards of the team that scored (R.5.1)"
    -- A seat answers the open window. In the environment everybody is asked, and the
    -- window closes with the last answer (R.8.9, G.1); on the website the clock closes it.
    answer s a answers = do
      needSeat s
      need (s `M.notMember` answers) "that seat has answered this window already (G.4)"
      let answers' = M.insert s a answers
      return $ if way p == Environment && M.size answers' == 6
                 then closeWindow answers' p
                 else p { stage = Window answers' }
    describe now = case now of
      Window _     -> "while a declaration window is open (R.4.2, R.8.3)"
      Turn         -> "while the current player is to act (R.3.1)"
      Assigning _  -> "while the cards of a call are being assigned (R.4.3)"
      Choosing _ _ -> "while the caller chooses who takes the turn (R.5.2)"
      Voting {}    -> "while a team votes on who takes the turn (R.5.2)"
      RunOut _     -> "in run-out before the selected caller has named a set (R.6.2)"
      Over _       -> "once the game is over (R.7)"

-- | Everything that can happen now: what each seat may do, and what a clock may do.
moves :: Position -> [Action]
moves p = case stage p of
    Turn -> [Ask a o c | a <- current
                       , o <- candidates p (otherTeam (teamOf a))
                       , let mine = hand p a
                       , k <- inPlay p, any ((== k) . setOf) mine
                       , c <- cardsOf k, c `notElem` mine]                    -- R.3.2
         ++ case way p of
              Environment -> [Call a k | a <- current, k <- inPlay p]         -- R.4.2
              Website     -> [Declare s k | s <- seats, k <- inPlay p]        -- R.8.3
    Window answers ->
         let waiting = [s | s <- seats, s `M.notMember` answers]
         in [Declare s k | s <- waiting, k <- inPlay p]                       -- R.4.2
         ++ case way p of
              Environment -> [Pass s | s <- waiting]
              Website     -> [CloseWindow]                                    -- R.8.3
    Assigning call -> [Assign s hs | let s = caller call
                                   , hs <- replicateM 6 (members (teamOf s))] -- R.4.1
                      ++ clock                                                -- R.4.3
    Choosing s _     -> [Choose s to | to <- candidates p (teamOf s)] ++ clock           -- R.5
    Voting t votes _ -> [Vote s to | s <- members t, s `M.notMember` votes
                                   , to <- candidates p t] ++ clock                      -- R.5.2
    RunOut s -> [Call s k | k <- inPlay p]                                    -- R.6.2
    Over _   -> []                                                            -- R.7
  where
    current = maybe [] pure (turn p)
    clock   = [TimeRanOut | way p == Website]                                 -- R.8.6
