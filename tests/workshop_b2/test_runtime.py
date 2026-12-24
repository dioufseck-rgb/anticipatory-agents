import csv,io,json,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from studies.workshop_b2 import runtime


class RuntimeTests(unittest.TestCase):
    def test_windows_auto_selects_native_and_rejects_bwrap(self):
        with patch.object(runtime.sys,'platform','win32'):
            self.assertEqual(runtime.resolve().backend,'native')
            with self.assertRaisesRegex(RuntimeError,'requires Linux'):runtime.resolve('bwrap')

    def test_native_worker_uses_utf8_and_filters_credential_environment(self):
        with tempfile.TemporaryDirectory(prefix='b2 native, ') as folder:
            source=Path(folder)/'model.py'
            source.write_text('''import os
def advance(state,action,until,outcomes):
    return {'text':'modèle', 'keys_absent':not any(k in os.environ for k in ['OPENAI_API_KEY','B2_TEST_SECRET']), 'cwd':os.getcwd()}
''',encoding='utf-8')
            with patch.dict(os.environ,{'OPENAI_API_KEY':'offline-canary','B2_TEST_SECRET':'offline-canary'}):
                result=runtime.resolve('native').run(source,[dict(state={},action=None,until=0,outcomes={})])
            self.assertEqual(result.returncode,0,result.stderr)
            row=json.loads(result.stdout)[0]
            self.assertIsNone(row['error']);self.assertTrue(row['value']['keys_absent'])
            self.assertEqual(row['value']['text'],'modèle')
            self.assertFalse(Path(row['value']['cwd']).exists())

    def test_native_nonterminating_candidate_times_out(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'model.py';source.write_text('while True: pass\n',encoding='utf-8')
            with self.assertRaises(subprocess.TimeoutExpired):runtime.resolve('native').run(source,[],timeout=0.5)

    def test_mount_preserves_windows_drive_spaces_and_commas(self):
        source=r'C:\Users\Research, Lab\model.py'
        fields=next(csv.reader(io.StringIO(runtime.bind_mount(source))))
        self.assertEqual(fields,['type=bind','src='+source,'dst=/candidate/model.py','readonly'])

    def test_docker_requires_linux_and_pins_image_identity(self):
        digest='sha256:'+'a'*64
        replies=[subprocess.CompletedProcess([],0,'linux\n'),subprocess.CompletedProcess([],0,digest+'\n')]
        with patch.object(runtime.subprocess,'run',side_effect=replies) as run:
            selected=runtime.resolve('docker','some-tag')
        self.assertEqual(selected.identifier,digest)
        self.assertEqual(run.call_args_list[1].args[0][-1],'some-tag')
        with patch.object(runtime.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'windows\n')) as run:
            with self.assertRaisesRegex(RuntimeError,'Linux containers'):runtime.resolve('docker')
        self.assertEqual(run.call_count,1)

    def test_missing_docker_does_not_fall_back_to_host_execution(self):
        with patch.object(runtime.subprocess,'run',side_effect=FileNotFoundError):
            with self.assertRaisesRegex(RuntimeError,'Start Docker Desktop'):runtime.resolve('docker')

    def test_command_isolated_and_windows_compatible(self):
        with patch.object(runtime.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'[]')) as run:
            runtime.Runtime('docker','sha256:fixture').run(Path('candidate.py'),[])
        call=run.call_args_list[0];cmd=call.args[0]
        self.assertNotIn('pass_fds',call.kwargs);self.assertNotIn('shell',call.kwargs)
        self.assertNotIn('env',call.kwargs);self.assertNotIn('-e',cmd)
        self.assertIn('--read-only',cmd);self.assertIn('no-new-privileges',cmd)
        self.assertEqual(cmd[cmd.index('--network')+1],'none')
        self.assertEqual(cmd[cmd.index('--cap-drop')+1],'ALL')
        self.assertEqual(cmd.count('--mount'),1)
        self.assertEqual(cmd[-5:],['sha256:fixture','python','-I','/app/worker.py','/candidate/model.py'])
        name=cmd[cmd.index('--name')+1]
        self.assertEqual(run.call_args_list[1].args[0],['docker','rm','-f',name])

    def test_timeout_removes_named_container_and_propagates(self):
        with patch.object(runtime.subprocess,'run',side_effect=[subprocess.TimeoutExpired('docker',1),subprocess.CompletedProcess([],0)]) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                runtime.Runtime('docker','sha256:fixture').run(Path('candidate.py'),[],timeout=1)
        self.assertEqual(run.call_count,2)
        self.assertEqual(run.call_args_list[1].args[0][:3],['docker','rm','-f'])


if __name__=='__main__':unittest.main()
