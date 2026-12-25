import time
from board import Board
from game import GameState

b = Board.initial()

t = time.time()
for _ in range(100):
    b.pawn_moves(0)
print("pawn_moves x100:", round(time.time()-t, 4))

t = time.time()
for _ in range(20):
    b.wall_moves(0)
print("wall_moves x20:", round(time.time()-t, 4))

t = time.time()
for _ in range(1000):
    b.shortest_path_len(0)
print("shortest_path x1000:", round(time.time()-t, 4))

t = time.time()
for _ in range(1000):
    b._reaches(b, 0); b._reaches(b, 1)
print("reaches x1000 (both):", round(time.time()-t, 4))

# full legal moves generation
t = time.time()
for _ in range(50):
    b.all_legal_moves(0)
print("all_legal_moves x50:", round(time.time()-t, 4))
