# Windows Flutter launcher diagnostics

The installed Flutter launcher intermittently reported
`Unable to determine engine version` and `Access is denied`.
The engine version file and cached engine stamp matched during inspection.
The vendor's `shared.bat` invokes `update_engine_version.ps1` and reports
this generic error when that invocation fails.

The direct Windows PowerShell script launch was blocked by its execution
policy. PowerShell 7 ran the same vendor probe successfully under its existing
policy. The vendor batch file itself contains process-scoped execution-policy
and file-unblocking commands. No execution policy, firewall, antivirus, Git
trust setting or security exclusion was changed for this investigation.
The precise cause of the intermittent failures remains unconfirmed.

Use an organization-approved Flutter installation and launcher on a host
where its required scripts and child processes are permitted. If the host
blocks the vendor launcher, the owner or administrator must review the
vendor's launcher against the applicable security policy. Do not override
managed policy or disable protections. Check executable resolution with
`where.exe pwsh` and `where.exe powershell`, and check each host's effective
policy with `Get-ExecutionPolicy -List`.

References include [Flutter's Windows launcher issue tracker](https://github.com/flutter/flutter/issues/191248)
and [Microsoft's execution-policy documentation](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies).
The issue tracker describes a different possible cause and does not establish
that the same cause applies here.
