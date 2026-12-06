WITH class_sets(set_name, category) AS (
    VALUES
        ('living_room', 'couch'), ('living_room', 'tv'),
        ('road', 'car'), ('road', 'truck'),
        ('table_setting', 'dining table'), ('table_setting', 'cup'),
        ('table_setting', 'fork'), ('table_setting', 'knife'),
        ('waterfront', 'boat'), ('waterfront', 'person'),
        ('workstation', 'laptop'), ('workstation', 'keyboard'), ('workstation', 'mouse')
),
set_sizes AS (
    SELECT set_name, count(*) AS class_count
    FROM class_sets
    GROUP BY set_name
),
boxes AS (
    SELECT
        image_id,
        unnest(objects.category) AS category,
        unnest(objects.bbox) AS bbox
    FROM annotations
),
qualifying AS (
    SELECT DISTINCT image_id, category
    FROM boxes
    WHERE bbox[3] - bbox[1] >= 20
      AND bbox[3] - bbox[1] > bbox[4] - bbox[2]
)
SELECT s.set_name, q.image_id
FROM class_sets AS s
JOIN qualifying AS q ON q.category = s.category
JOIN set_sizes AS z ON z.set_name = s.set_name
GROUP BY s.set_name, q.image_id, z.class_count
HAVING count(*) = z.class_count
ORDER BY s.set_name, q.image_id;
