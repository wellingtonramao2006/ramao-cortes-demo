import unittest
from unittest.mock import Mock, patch

from screens import theme


class ThemeFactoryTests(unittest.TestCase):
    def test_action_presets_are_applied_at_creation_and_keep_explicit_state(self):
        with patch.object(theme.ctk, "CTkButton") as button_factory:
            theme.create_button(
                object(),
                "Salvar",
                variant="primary",
                state="disabled",
                fg_color="#123456",
            )

        options = button_factory.call_args.kwargs
        self.assertEqual(options["fg_color"], "#123456")
        self.assertEqual(options["state"], "disabled")
        self.assertEqual(options["corner_radius"], theme.RAIO_CONTROLE)
        self.assertEqual(options["height"], 38)

    def test_unknown_button_variant_is_rejected(self):
        with patch.object(theme.ctk, "CTkButton") as button_factory:
            with self.assertRaises(ValueError):
                theme.create_button(object(), "Ação", variant="unknown")
        button_factory.assert_not_called()

    def test_card_and_entry_keep_semantic_overrides(self):
        with patch.object(theme.ctk, "CTkFrame") as frame_factory:
            theme.create_card(object(), fg_color=theme.COR_CARD_ELEVADO)
        with patch.object(theme.ctk, "CTkEntry") as entry_factory:
            theme.create_entry(object(), border_color=theme.COR_VERDE)

        self.assertEqual(
            frame_factory.call_args.kwargs["fg_color"], theme.COR_CARD_ELEVADO
        )
        self.assertEqual(
            entry_factory.call_args.kwargs["border_color"], theme.COR_VERDE
        )
        self.assertEqual(entry_factory.call_args.kwargs["height"], 38)

    def test_page_header_constructs_title_and_subtitle_on_each_call(self):
        with patch.object(theme.ctk, "CTkFrame") as frame_factory:
            frames = [Mock() for _ in range(5)]
            frame_factory.side_effect = frames
            with patch.object(theme.ctk, "CTkLabel") as label_factory:
                header, actions = theme.create_page_header(
                    object(), "Clientes", "Cadastro e histórico"
                )

        self.assertIs(header, frames[0])
        self.assertIs(actions, frames[4])
        labels = [call.kwargs["text"] for call in label_factory.call_args_list]
        self.assertIn("Clientes", labels)
        self.assertIn("Cadastro e histórico", labels)


if __name__ == "__main__":
    unittest.main()
