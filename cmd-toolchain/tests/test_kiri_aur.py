import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
from cmd_toolchain.container_selection import plan_engines, kiri_aur_command, install_kiri_aur
from cmd_toolchain.installation_pipeline import selection_plan, install_selection

def paru_only(name):
    return '/usr/bin/paru' if name == 'paru' else None

class KiriAUR(unittest.TestCase):
    def test_default_and_alternative(self):
        plan = plan_engines(['kiri'], installed={}, which=paru_only)
        self.assertEqual(plan['aur'], ['kiri-bin'])
        self.assertEqual(plan['pacman'], [])
        self.assertFalse(plan['deferred'])
        self.assertIn('--review',plan['aur_commands'][0])
        self.assertEqual(kiri_aur_command(paru_only, 'kiri-desktop-bin')[-1], 'kiri-desktop-bin')
        with self.assertRaises(ValueError):
            kiri_aur_command(paru_only, 'arbitrary-package')

    def test_yay_alternative(self):
        cmd = kiri_aur_command(lambda n: '/usr/bin/yay' if n=='yay' else None)
        self.assertIn('--editmenu',cmd)
        self.assertNotIn('--noconfirm',cmd)

    def test_no_helper_and_conflict(self):
        self.assertIn('kiri',plan_engines(['kiri'], which=lambda _:None)['deferred'])
        self.assertIn('kiri',plan_engines(['kiri'], installed={'kiri-git':'1'}, which=paru_only)['deferred'])
        self.assertFalse(plan_engines(['kiri'], installed={'kiri-git':'1'}, which=paru_only)['aur'])

    def test_existing_executable(self):
        self.assertEqual(plan_engines(['kiri'], which=lambda n:'/usr/bin/kiri' if n=='kiri' else None)['already_installed'],['kiri'])

    def test_preview_and_apply(self):
        with patch('cmd_toolchain.container_selection.shutil.which', side_effect=paru_only), patch('cmd_toolchain.container_selection.install_kiri_aur', return_value={'installed':True}) as installer:
            plan = selection_plan(engines=['kiri'],inventory={})
            self.assertTrue(plan['can_apply'])
            self.assertFalse(plan['executed'])
            installer.assert_not_called()
            result = install_selection(engines=['kiri'],inventory={},apply=True)
            self.assertTrue(result['executed'])
            installer.assert_called_once_with(plan['engine_plan']['aur_commands'][0])

    def test_install_verifies_executable_and_never_starts_service(self):
        runner = Mock(return_value=SimpleNamespace(returncode=0))
        cmd = kiri_aur_command(paru_only)
        with self.assertRaises(RuntimeError):
            install_kiri_aur(cmd, runner=runner, which=paru_only)
        runner.reset_mock()
        result = install_kiri_aur(cmd, runner=runner, which=lambda n: '/usr/bin/'+n if n in ('paru','kiri') else None)
        self.assertTrue(result['installed'])
        self.assertFalse(result['services_started_by_toolset'])
        runner.assert_called_once_with(cmd,check=False)
