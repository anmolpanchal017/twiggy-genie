
BEGIN;

-- User profiles
CREATE TABLE public.profiles (
    id UUID PRIMARY KEY
        REFERENCES auth.users(id)
        ON DELETE CASCADE,

    full_name TEXT NOT NULL DEFAULT '',

    city TEXT CHECK (
        city IN (
            'Bengaluru',
            'Mumbai',
            'Delhi',
            'Hyderabad',
            'Chennai',
            'Pune'
        )
    ),

    address TEXT NOT NULL DEFAULT '',

    lat DOUBLE PRECISION
        CHECK (lat BETWEEN -90 AND 90),

    lng DOUBLE PRECISION
        CHECK (lng BETWEEN -180 AND 180),

    diet TEXT NOT NULL DEFAULT 'veg'
        CHECK (
            diet IN (
                'veg',
                'jain',
                'eggetarian',
                'nonveg'
            )
        ),

    allergens TEXT[] NOT NULL DEFAULT '{}',

    default_budget INTEGER NOT NULL DEFAULT 500
        CHECK (default_budget > 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT valid_coordinates CHECK (
        (lat IS NULL AND lng IS NULL)
        OR
        (lat IS NOT NULL AND lng IS NOT NULL)
    )
);

-- Automatically update timestamps
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER profiles_updated_at
BEFORE UPDATE ON public.profiles
FOR EACH ROW
EXECUTE FUNCTION public.set_updated_at();

-- Automatically create profile after signup
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.profiles (
        id,
        full_name
    )
    VALUES (
        NEW.id,
        COALESCE(
            NEW.raw_user_meta_data ->> 'full_name',
            ''
        )
    );

    RETURN NEW;
END;
$$;

CREATE TRIGGER on_auth_user_created
AFTER INSERT ON auth.users
FOR EACH ROW
EXECUTE FUNCTION public.handle_new_user();

-- Create profiles for any existing users
INSERT INTO public.profiles (id, full_name)
SELECT
    id,
    COALESCE(raw_user_meta_data ->> 'full_name', '')
FROM auth.users
ON CONFLICT (id) DO NOTHING;

-- Enable Row Level Security
ALTER TABLE public.profiles
ENABLE ROW LEVEL SECURITY;

-- Database permissions
REVOKE ALL ON public.profiles
FROM anon, authenticated;

GRANT SELECT ON public.profiles
TO authenticated;

GRANT UPDATE (
    full_name,
    city,
    address,
    lat,
    lng,
    diet,
    allergens,
    default_budget
)
ON public.profiles TO authenticated;

GRANT ALL ON public.profiles
TO service_role;

-- Users can read only their own profile
CREATE POLICY "Users can read own profile"
ON public.profiles
FOR SELECT
TO authenticated
USING ((SELECT auth.uid()) = id);

-- Users can update only their own profile
CREATE POLICY "Users can update own profile"
ON public.profiles
FOR UPDATE
TO authenticated
USING ((SELECT auth.uid()) = id)
WITH CHECK ((SELECT auth.uid()) = id);

-- Restrict direct function execution
REVOKE EXECUTE ON FUNCTION public.handle_new_user()
FROM PUBLIC, anon, authenticated;

COMMIT;
