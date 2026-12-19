from allauth.account.adapter import DefaultAccountAdapter


class KontoAdapter(DefaultAccountAdapter):
    """Konten legt die Plattform an. Selbst registrieren kann sich niemand."""

    def is_open_for_signup(self, request):
        return False
