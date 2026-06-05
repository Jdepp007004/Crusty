import duckdb

conn = duckdb.connect("data/er.duckdb")
count = conn.execute("""
    SELECT COUNT(*) FROM records l 
    INNER JOIN records r 
    ON substr(l.name_normalized, 1, 3) = substr(r.name_normalized, 1, 3) 
    WHERE l.source='edgar' AND r.source='gleif'
""").fetchone()[0]

print("Pairs for substr 3:", count)

count2 = conn.execute("""
    SELECT COUNT(*) FROM records l 
    INNER JOIN records r 
    ON substr(l.name_normalized, 1, 4) = substr(r.name_normalized, 1, 4) 
    WHERE l.source='edgar' AND r.source='gleif'
""").fetchone()[0]

print("Pairs for substr 4:", count2)
