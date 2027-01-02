import unittest

import fashion


class FashionMetadataTests(unittest.TestCase):
    def test_overlay_layout_does_not_mutate_metadata(self):
        before = fashion.build_description("Soft Academia", "Goth", "outfits")
        original_layout = dict(fashion.CAPTION_LAYOUT)
        fashion.fit_label("An Extremely Long Option Name That Must Shrink", 390)
        fashion.draw_choice_label  # Overlay rendering is intentionally separate.
        after = fashion.build_description("Soft Academia", "Goth", "outfits")
        self.assertEqual(before, after)
        self.assertEqual(original_layout, fashion.CAPTION_LAYOUT)

    def test_long_option_name_clamps_to_safe_width(self):
        label, chosen_font = fashion.fit_label(
            "An Extremely Long Option Name That Must Shrink Cleanly", 390
        )
        measure = fashion.ImageDraw.Draw(fashion.Image.new("RGB", (1, 1)))
        width = measure.textbbox((0, 0), label, font=chosen_font)[2]
        self.assertLessEqual(width, 390)
        top_box = fashion.choice_label_bounds(label, 15)
        bottom_box = fashion.choice_label_bounds(label, 365)
        self.assertGreaterEqual(top_box[1], 0)
        self.assertLessEqual(top_box[3], 405)
        self.assertGreaterEqual(bottom_box[1], 0)
        self.assertLessEqual(bottom_box[3], 405)
        # Global panel positions leave the pink OR divider (y=476..548) clear.
        top_global = (top_box[1] + 42, top_box[3] + 42)
        bottom_global = (bottom_box[1] + 577, bottom_box[3] + 577)
        self.assertLess(top_global[1], 476)
        self.assertGreater(bottom_global[0], 548)

    def test_description_has_inline_lowercase_hashtags(self):
        result = fashion.build_description("Soft Academia", "Goth")
        self.assertIn("Soft Academia or Goth what's your favourite outfits", result)
        self.assertIn("#softacademia #goth", result)
        self.assertIn("#aesthetic #choose #cute #challenge", result)
        self.assertNotIn("\n#", result)

    def test_short_has_six_pairs_and_up_to_12_photo_options(self):
        self.assertEqual(fashion.ROUND_COUNT, 6)
        self.assertEqual(len(fashion.STYLE_CATALOG), 38)
        self.assertEqual(len(set(fashion.STYLE_CATALOG)), 38)
        self.assertIn("coquette", fashion.STYLE_CATALOG)
        self.assertIn("streetwear", fashion.STYLE_CATALOG)
        self.assertNotIn("GOTH_SUBSTYLES", fashion.__dict__)
        self.assertNotIn("PREPPY_SUBSTYLES", fashion.__dict__)
        self.assertAlmostEqual(fashion.DURATION, 39.0, places=2)
        self.assertAlmostEqual(fashion.ROUND_SECONDS, 6.3166667, places=2)
        self.assertAlmostEqual(fashion.round_duration(3), 12.4833333, places=2)

    def test_partial_pairs_keep_the_same_total_duration(self):
        for pair_count in range(1, fashion.ROUND_COUNT + 1):
            seconds = fashion.round_duration(pair_count)
            rendered_duration = (
                fashion.INTRO_SECONDS
                + pair_count * seconds
                - pair_count * fashion.TRANSITION_SECONDS
            )
            self.assertAlmostEqual(rendered_duration, 39.0, places=6)

    def test_legacy_openverse_collection_catalogue_is_not_provider_count(self):
        self.assertEqual(len(fashion.OPENVERSE_SOURCE_DISPLAY_NAMES), 20)
        import fashion_sources
        self.assertEqual(len(fashion_sources.PROVIDERS), 2)
        self.assertEqual(len({name for name, _ in fashion_sources.PROVIDERS}), 2)
        self.assertIn("Flickr", fashion.OPENVERSE_SOURCE_DISPLAY_NAMES)
        self.assertIn("Wikimedia Commons", fashion.OPENVERSE_SOURCE_DISPLAY_NAMES)
        self.assertIn("Europeana", fashion.OPENVERSE_SOURCE_DISPLAY_NAMES)
        self.assertIn("New York Public Library", fashion.OPENVERSE_SOURCE_DISPLAY_NAMES)
        self.assertTrue(any("Commons" in layer for layer in fashion.FALLBACK_LAYERS))
        self.assertTrue(any("Library of Congress" in layer for layer in fashion.FALLBACK_LAYERS))

 
    def test_independent_stock_sources_are_real_optional_providers(self):
        import fashion_sources
        names = {name for name, _ in fashion_sources.PROVIDERS}
        self.assertEqual(names, {"Commonkite", "Pixabay"})
        self.assertIn("Commonkite", fashion_sources.KEYLESS_PROVIDERS)
        self.assertEqual(dict(fashion_sources.PROVIDERS)["Pixabay"], "PIXABAY_API_KEY")

    def test_openverse_anonymous_page_size_stays_within_api_limit(self):
        self.assertEqual(fashion.OPENVERSE_PAGE_SIZE, 20)

    def test_commons_license_normalization_rejects_noncommercial(self):
        self.assertEqual(fashion.normalize_commons_license("CC BY 4.0"), "by")
        self.assertEqual(fashion.normalize_commons_license("CC BY-SA 4.0"), "by-sa")
        self.assertEqual(fashion.normalize_commons_license("CC0 1.0"), "cc0")
        self.assertEqual(fashion.normalize_commons_license("Public Domain Mark"), "pdm")
        self.assertEqual(fashion.normalize_commons_license("CC BY-NC 4.0"), "noncommercial")
        self.assertEqual(fashion.normalize_commons_license("CC BY-NC-SA 4.0"), "noncommercial")
        self.assertEqual(fashion.normalize_commons_license("CC-BY-4.0"), "by")
        self.assertEqual(fashion.normalize_commons_license("CC-BY-SA-4.0"), "by-sa")
        self.assertEqual(fashion.normalize_commons_license("Attribution 4.0 International"), "by")
        self.assertEqual(fashion.normalize_commons_license("CC-BY-ND-4.0"), "no-derivatives")

    def test_photo_matcher_rejects_generic_portrait_with_one_garment_clue(self):
        self.assertFalse(
            fashion.photo_matches_requested_style(
                "Portrait of a man wearing a velvet top and long dark skirt",
                "vampire goth",
                "velvet top",
                "long dark skirt",
            )
        )

    def test_photo_matcher_accepts_one_garment_when_style_is_clear(self):
        self.assertTrue(
            fashion.photo_matches_requested_style(
                "Women's romantic goth complete outfit flat lay collage with lace blouse, skirt, shoes and accessories",
                "romantic goth",
                "lace blouse",
                "flowing black skirt",
            )
        )

    def test_photo_matcher_accepts_exact_style_with_both_garments(self):
        self.assertTrue(
            fashion.photo_matches_requested_style(
                "Women's romantic goth complete outfit flat lay collage with lace blouse, flowing black skirt, shoes and accessories",
                "romantic goth",
                "lace blouse",
                "flowing black skirt",
            )
        )

    def test_photo_matcher_rejects_landscape_even_when_title_mentions_goth(self):
        self.assertFalse(
            fashion.photo_matches_requested_style(
                "Victorian goth fashion near a coastal landscape",
                "victorian goth",
                "high-neck blouse",
                "long layered skirt",
            )
        )

    def test_photo_matcher_accepts_family_metadata_with_person_and_garment(self):
        self.assertTrue(
            fashion.photo_matches_requested_style(
                "Women's goth clothing collage flatlay with black lace outfit, skirt, shoes and accessories",
                "romantic goth",
                "lace blouse",
                "flowing black skirt",
            )
        )

    def test_photo_label_does_not_invent_unseen_substyle(self):
        self.assertEqual(
            fashion.label_from_photo("Goth women's flat lay outfit collage with black clothing", "victorian goth"),
            "Goth",
        )
        self.assertEqual(
            fashion.label_from_photo("Romantic goth women's flat lay outfit collage with lace and accessories", "romantic goth"),
            "Romantic Goth",
        )

    def test_photo_matcher_rejects_single_generic_style_keyword(self):
        self.assertFalse(
            fashion.photo_matches_requested_style(
                "A black top and dark skirt in a casual portrait",
                "classic goth",
                "black fitted top",
                "long dark skirt",
            )
        )

    def test_upload_refuses_to_upload_fewer_than_six_pairs(self):
        with self.assertRaisesRegex(RuntimeError, "expected 12 photo options for 6 pairs"):
            fashion.upload("unused.mp4", "18+", ["only one option"])

    def test_render_rejects_more_than_six_pairs_before_encoding(self):
        too_many_pairs = [(None, None)] * (fashion.ROUND_COUNT + 1)
        with self.assertRaisesRegex(ValueError, "between 1 and 6 pairs"):
            fashion.render(123, "18+", too_many_pairs)

    def test_render_rejects_zero_pairs_before_encoding(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 6 pairs"):
            fashion.render(123, "18+", [])


if __name__ == "__main__":
    unittest.main()
