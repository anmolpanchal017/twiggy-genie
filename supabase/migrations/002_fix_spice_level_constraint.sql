BEGIN;

-- Dataset contains spice levels from 0 to 5,
-- despite the README specifying 1 to 5.

ALTER TABLE public.dishes
DROP CONSTRAINT dishes_spice_level_check;

ALTER TABLE public.dishes
ADD CONSTRAINT dishes_spice_level_check
CHECK (spice_level BETWEEN 0 AND 5);

COMMIT;