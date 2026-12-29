# -*- coding: utf-8 -*-
# taken from mytube plugin

from __future__ import print_function
from enigma import eTimer
from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.Button import Button
from Components.Label import Label
from Components.Sources.List import List
from Components.Sources.StaticText import StaticText
from Components.MultiContent import MultiContentEntryText
from Components.Task import job_manager

# for locale (gettext)
from . import _


class TaskListScreen(Screen):
	skin = """
		<screen name="TaskListScreen" position="center,center" size="720,560" resolution="1280,720" title="Task list">
			<widget source="tasklist" render="Listbox" position="10,10" size="690,490" zPosition="7" scrollbarMode="showOnDemand">
				<convert type="TemplatedMultiContent">
					{"template": [
							MultiContentEntryText(pos = (5, 1), size = (675, 24), font=1, flags = RT_HALIGN_LEFT, text = 1), # name
							MultiContentEntryText(pos = (5, 25), size = (150, 24), font=1, flags = RT_HALIGN_LEFT, text = 2), # state
							MultiContentEntryProgress(pos = (160, 25), size = (390, 20), percent = -3), # progress
							MultiContentEntryText(pos = (560, 25), size = (100, 24), font=1, flags = RT_HALIGN_RIGHT, text = 4), # percentage
						],
					"fonts": [gFont("Regular", 22),gFont("Regular", 18)],
					"itemHeight": 50
					}
				</convert>
			</widget>
			<ePixmap position="10,522" size="20,20" zPosition="1" pixmap="/usr/lib/enigma2/python/Plugins/Extensions/FileCommander/pic/button_red.png" scale="1" transparent="1" alphatest="blend"/>
			<widget source="key_red" render="Label" position="40,520" size="260,25" transparent="1" font="Regular;20"/>
		</screen>"""

	def __init__(self, session, tasklist):
		Screen.__init__(self, session)
		self.session = session
		self.tasklist = tasklist
		self["tasklist"] = List(self.tasklist)

		self["shortcuts"] = ActionMap(["ShortcutActions", "WizardActions", "MediaPlayerActions"],
		{
			"ok": self.keyOK,
			"back": self.keyCancel,
			"red": self.keyCancel,
		}, -1)

		self["key_red"] = StaticText(_("Close"))

		self.onLayoutFinish.append(self.layoutFinished)
		self.onShown.append(self.setWindowTitle)
		self.onClose.append(self.__onClose)
		self.Timer = eTimer()
		self.Timer.callback.append(self.TimerFire)

	def __onClose(self):
		del self.Timer

	def layoutFinished(self):
		self.Timer.startLongTimer(1)

	def TimerFire(self):
		self.Timer.stop()
		self.rebuildTaskList()

	def rebuildTaskList(self):
		idx = self['tasklist'].getIndex()
		self.tasklist = []
		for job in job_manager.getPendingJobs():
			#self.tasklist.append((job,job.name,job.getStatustext(),int(100*job.progress/float(job.end)) ,str(100*job.progress/float(job.end)) + "%" ))
			progress = job.getProgress()
			if job.name.startswith(_('Run script')) and job.status == job.IN_PROGRESS: #fake progress for scripts
				if progress >= 99:
					job.tasks[job.current_task].setProgress(51)
				else:
					job.tasks[job.current_task].setProgress(progress + 1)
			self.tasklist.append((job, job.name, job.getStatustext(), progress, str(progress) + " %"))
		self['tasklist'].setList(self.tasklist)
		self['tasklist'].updateList(self.tasklist)
		self['tasklist'].setIndex(idx)
		self.Timer.startLongTimer(1)

	def setWindowTitle(self):
		self.setTitle(_("Task list"))

	def keyOK(self):
		current = self["tasklist"].getCurrent()
		print(current)
		if current:
			job = current[0]
			from Screens.TaskView import JobView
			self.session.openWithCallback(self.JobViewCB, JobView, job)

	def JobViewCB(self, why):
		print("WHY---", why)

	def keyCancel(self):
		self.close()

	def keySave(self):
		self.close()
