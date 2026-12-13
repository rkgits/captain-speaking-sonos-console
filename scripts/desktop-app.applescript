-- Captain Speaking: Mac desktop app.
-- Built into "Captain Speaking.app" by scripts/install-desktop-app.sh (the project folder path
-- below is filled in at that time). Double-click: start the server if needed and open the Share
-- page. Quit (Dock, right-click, Quit): stop the server, but only if this app started it.

property projectDir : "__PROJECT_DIR__"
property portNumber : "8787"
property startedPid : ""

on run
	my launchOrOpen()
end run

-- Double-clicking the icon again while it is running
on reopen
	my launchOrOpen()
end reopen

on quit
	my stopServer()
	continue quit
end quit

on launchOrOpen()
	if not my serverIsUp() then
		try
			set startCmd to "export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH; cd " & quoted form of projectDir & "; nohup /bin/bash ./start.command >> \"$HOME/Library/Logs/captain-speaking.log\" 2>&1 & echo $!"
			set startedPid to do shell script startCmd
		on error errMsg
			display dialog "Captain Speaking could not start." & return & return & errMsg buttons {"OK"} default button 1 with icon stop
			set startedPid to ""
			quit
			return
		end try
		repeat 80 times -- up to about 40 seconds (the first start also installs packages)
			if my serverIsUp() then exit repeat
			delay 0.5
		end repeat
	end if
	if my serverIsUp() then
		open location "http://localhost:" & portNumber & "/share"
	else
		display dialog "Captain Speaking is taking longer than expected to start." & return & return & "Details are in the log: ~/Library/Logs/captain-speaking.log" buttons {"OK"} default button 1 with icon caution
	end if
end launchOrOpen

on serverIsUp()
	try
		do shell script "/usr/bin/curl -s -o /dev/null -m 2 http://localhost:" & portNumber & "/state"
		return true
	on error
		return false
	end try
end serverIsUp

on stopServer()
	if startedPid is not "" then
		try
			-- Only stop the process if it is still our start script (the id could have been reused)
			do shell script "ps -p " & startedPid & " -o command= | grep -q start.command && kill -TERM " & startedPid
		end try
		set startedPid to ""
	end if
end stopServer
