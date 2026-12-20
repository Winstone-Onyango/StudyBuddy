from django.test import TestCase
from django.urls import reverse
from .models import Message, Room, Topic, User


class RoomMessageTests(TestCase):
	def setUp(self):
		self.host = User.objects.create_user(
			username='host', email='host@example.com', password='test-password'
		)
		self.member = User.objects.create_user(
			username='member', email='member@example.com', password='test-password'
		)
		self.topic = Topic.objects.create(name='Python')
		self.room = Room.objects.create(
			host=self.host, topic=self.topic, name='Python study group'
		)
		self.message = Message.objects.create(
			user=self.member, room=self.room, body='Let us practice loops.'
		)

	def test_room_creator_can_pin_and_unpin_a_room_message(self):
		self.client.force_login(self.host)
		pin_url = reverse('pin-message', args=[self.room.id, self.message.id])

		response = self.client.post(pin_url)
		self.room.refresh_from_db()
		self.assertRedirects(response, reverse('room', args=[self.room.id]))
		self.assertEqual(self.room.pinned_message, self.message)

		response = self.client.post(pin_url)
		self.room.refresh_from_db()
		self.assertRedirects(response, reverse('room', args=[self.room.id]))
		self.assertIsNone(self.room.pinned_message)

	def test_non_creator_cannot_pin_a_message(self):
		self.client.force_login(self.member)

		response = self.client.post(
			reverse('pin-message', args=[self.room.id, self.message.id])
		)

		self.assertEqual(response.status_code, 403)
		self.room.refresh_from_db()
		self.assertIsNone(self.room.pinned_message)

	def test_creator_cannot_pin_a_message_from_another_room(self):
		other_room = Room.objects.create(
			host=self.host, topic=self.topic, name='Another study group'
		)
		other_message = Message.objects.create(
			user=self.member, room=other_room, body='Belongs to a different room.'
		)
		self.client.force_login(self.host)

		response = self.client.post(
			reverse('pin-message', args=[self.room.id, other_message.id])
		)

		self.assertEqual(response.status_code, 404)
		self.room.refresh_from_db()
		self.assertIsNone(self.room.pinned_message)

	def test_room_message_is_trimmed_before_saving(self):
		self.client.force_login(self.member)

		response = self.client.post(
			reverse('room', args=[self.room.id]),
			{'body': '  A useful coding tip.  '},
		)

		self.assertRedirects(response, reverse('room', args=[self.room.id]))
		self.assertTrue(
			Message.objects.filter(room=self.room, body='A useful coding tip.').exists()
		)

	def test_blank_room_message_is_not_saved(self):
		self.client.force_login(self.member)

		response = self.client.post(
			reverse('room', args=[self.room.id]), {'body': '   '}
		)

		self.assertRedirects(response, reverse('room', args=[self.room.id]))
		self.assertEqual(self.room.message_set.count(), 1)
