"""Optional, explicitly experimental KWin rim effect. Never part of bulk updates."""
from dataclasses import asdict
import re
from .scroll_cursor import CapsuleController, ScrollCursorError

class GlassRefractionController(CapsuleController):
    effect = 'parsglassrefraction'
    native_dir = 'glass_native'
    env_name = 'pars-glass-refraction.sh'

    def install(self):
        plugin = self.plugin_path()
        envfile = self.config/'plasma-workspace/env'/self.env_name
        for path in (plugin, envfile):
            if path.resolve() != path.absolute() or path.is_symlink():
                raise ScrollCursorError('Unsafe experimental glass path: '+str(path))
        return super().install()

    def report(self):
        result = asdict(self.status())
        result.update(experimental=True, rendered_rims=None, copied_texels=None)
        if result['loaded'] and not result['error']:
            try:
                msg = self.dbus('debug', self.effect, 'status')
                result['runtime'] = msg
                m = re.fullmatch(r'V10 experimental; draws=(\d+) copiedTexels=(\d+) failed=([01])', msg)
                if m:
                    result['rendered_rims'] = int(m[1])
                    result['copied_texels'] = int(m[2])
                    result['shader_failed'] = m[3] == '1'
                else:
                    result['error'] = 'Unexpected native refraction revision/readback.'
            except ScrollCursorError as exc:
                result['error'] = str(exc)
        return result

    def set_startup(self, enabled):
        if enabled:
            report=self.report()
            if report['error'] or not report['loaded'] or not report.get('rendered_rims') or report.get('shader_failed'):
                raise ScrollCursorError('Experimental refraction must render successfully in this session before startup can be enabled.')
        return super().set_startup(enabled)
