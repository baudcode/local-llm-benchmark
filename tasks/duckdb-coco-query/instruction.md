# Find images that hold every class of a set

Write one DuckDB SQL query and save it as `query.sql` in the root of the work folder.

## Data

`annotations.parquet` holds the object annotations of the COCO 2017 validation images
(4,952 images, one row for each image, no image bytes).

| Column | Type | Meaning |
|---|---|---|
| `image_id` | `BIGINT` | Id of the image. Each id occurs in one row only. |
| `width` | `BIGINT` | Image width in pixels. |
| `height` | `BIGINT` | Image height in pixels. |
| `objects` | `STRUCT(bbox_id BIGINT[], category VARCHAR[], bbox DOUBLE[][], area DOUBLE[])` | The objects of the image, as four lists of equal length. |

The four lists in `objects` are parallel: element `i` of each list describes object `i` of the image.

- `objects.category[i]` is the class name, in lower case, for example `person`, `dining table` or `tv`.
- `objects.bbox[i]` is a list of four numbers `[x_min, y_min, x_max, y_max]` in pixels.
  It is **not** `[x, y, width, height]`.
- Every box has `x_max > x_min` and `y_max > y_min`.
- Every image has at least one object.
- No value is `NULL`, and no list has a `NULL` element.

## Definitions

The box width of an object is `x_max - x_min`. The box height is `y_max - y_min`. The columns `width`
and `height` of the table are the size of the image. They are not used in these definitions.

An object **qualifies** when both conditions are true:

1. Its box width is at least 20 pixels (`box width >= 20`).
2. Its box is wider than it is tall: `box width / box height > 1`, which is the same as
   `box width > box height`. A square box does not qualify.

Use the `DOUBLE` values as they are. Do not round them.

There are five named class sets:

| Set name | Classes |
|---|---|
| `living_room` | `couch`, `tv` |
| `road` | `car`, `truck` |
| `table_setting` | `dining table`, `cup`, `fork`, `knife` |
| `waterfront` | `boat`, `person` |
| `workstation` | `laptop`, `keyboard`, `mouse` |

An image **matches** a set when, for **every** class of the set, the image holds at least one
qualifying object of that class. The qualifying objects of the different classes can be different
objects. Other objects in the image do not matter.

## Result

The query returns one row for each (set, image) pair that matches.

- Exactly two columns, in this order and with these names: `set_name` (`VARCHAR`), `image_id` (`BIGINT`).
- No duplicate rows. An image that matches two sets gives two rows.
- Rows are ordered by `set_name` ascending, then by `image_id` ascending.

## Rules for `query.sql`

- The file holds one `SELECT` statement. It can start with `WITH`. Do not add other statements.
  A semicolon at the end and SQL comments are permitted.
- The dialect is DuckDB 1.1.3.
- The query reads the data from a relation with the name `annotations`. Do not put a file name or a
  file path in the query.

## How the query is checked

The checker loads a parquet file into a relation with the name `annotations`, with the columns and
types of the table above. Then it runs your query and compares the rows with the correct rows. The
row order must be correct too.

It does this two times: one time with the `annotations.parquet` that you have, and one time with a
different file that has the same columns and types but other images and other image ids. All
statements of the section "Data" are true for that file too, except the number of images. Thus a
query that contains image ids cannot pass.

File access is off while the query runs, and the query must finish in 60 seconds.

To try the query yourself, make the relation first:

```sql
CREATE VIEW annotations AS SELECT * FROM read_parquet('annotations.parquet');
```
